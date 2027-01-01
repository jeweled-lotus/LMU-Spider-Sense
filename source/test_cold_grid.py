# GPL-3.0-or-later
"""Pre-race setup must work before the clock or the cached player advances."""
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch

from pyLMUSharedMemory import lmu_data
from telemetry import Reader, api


class ColdGridTest(TestCase):
    def setUp(self):
        data = lmu_data.LMUObjectOut()
        self.info = data.scoring.scoringInfo
        self.info.mTrackName = b"Monza"
        self.info.mLapDist = 5780.64
        self.info.mSession = 10
        self.info.mGamePhase = 9
        self.info.mInRealtime = False
        self.info.mCurrentET = 0
        self.info.mEndET = 5  # Placeholder until LMU confirms the race duration.
        self.info.mNumVehicles = 6

        rows = data.scoring.vehScoringInfo
        self.player = rows[5]
        self.player.mID = 17
        self.player.mDriverName = b"Driver"
        self.player.mVehicleName = b"Car 17"
        self.player.mVehicleClass = b"GT3"
        self.player.mEstimatedLapTime = 111.68
        self.player.mIsPlayer = True

        # The scoring table is available but the adapter has no local row yet.
        cached = lmu_data.LMUVehicleScoring()
        feed = SimpleNamespace(
            lmuScorInfo=self.info,
            lmuScorVeh=lambda index=None: cached if index is None else rows[index],
            lmuTeleVeh=lambda index=None: data.telemetry.telemInfo[0],
            isActive=False, isPaused=True, playerIndex=-1,
            start=lambda: None, stop=lambda: None,
        )
        self.enterContext(patch("http.client.HTTPConnection.request", side_effect=AssertionError))
        self.fetch = self.enterContext(patch("grid.fetch_limits", return_value=(900, 0)))
        self.qual = self.enterContext(patch("grid.qualifying_pace", return_value=None))
        with patch.object(api, "LMUInfo", return_value=feed):
            self.reader = Reader()
        self.addCleanup(self.reader.close)
        self.reader.mirror = self.reader.sense = self.reader.trace = False
        self.reader.badge = True

    def sample_setup(self):
        self.assertIsNone(self.reader.sample(0))
        # Wait for the real single-worker GridPlan queue, not the race clock.
        self.reader.damage.worker.submit(lambda: None).result(timeout=2)
        self.assertIsNone(self.reader.sample(.2))
        return self.reader.setup_laps

    def test_player_available_before_clock_starts(self):
        self.assertEqual(self.sample_setup(), 8.1)
        self.qual.assert_called_once_with("Monza", self.info.mLapDist, "Driver", "Car 17")
        self.fetch.assert_called_once()
        self.reader.badge = False
        self.reader.sample(.4)
        self.assertIsNone(self.reader.setup_laps)

    def test_disabled_does_not_query_race(self):
        self.reader.badge = False
        self.assertIsNone(self.sample_setup())
        self.fetch.assert_not_called()
        self.qual.assert_not_called()

    def test_practice_does_not_show_race_estimate(self):
        self.info.mSession = 1
        self.assertIsNone(self.sample_setup())
        self.fetch.assert_not_called()

    def test_next_race_same_track_new_duration(self):
        self.assertEqual(self.sample_setup(), 8.1)
        self.info.mInRealtime = True
        self.info.mGamePhase = 5
        self.reader.sample(1)
        self.info.mInRealtime = False
        self.info.mGamePhase = 9
        self.fetch.return_value = (600, 0)
        self.assertEqual(self.sample_setup(), 5.4)


if __name__ == "__main__":
    main()
