from concurrent.futures import Future
from unittest.mock import patch
from pause_menu import read_pause, PauseMenu

with patch("pause_menu.HTTPConnection") as client:
    reply=client.return_value.getresponse.return_value
    reply.status=200
    for state,expected in ((b'{"MultiStintState":"PAUSED","gamePhase":"GPHASE_GREEN"}',True),
                           (b'{"MultiStintState":"DRIVING","gamePhase":"GPHASE_GREEN"}',False),
                           (b'{"MultiStintState":"PAUSED_AI_IN_PIT"}',True),
                           (b'{}',None),(b'not JSON',None)):
        reply.read.return_value=state
        assert read_pause() is expected
    client.return_value.request.assert_called_with("GET","/rest/sessions/GetGameState")
    reply.status=503
    assert read_pause() is None
    client.return_value.request.side_effect=TimeoutError
    assert read_pause() is None

menu=PauseMenu()
try:
    with patch.object(menu.worker,"submit",side_effect=lambda fn:Future()) as submit:
        assert not menu.update(0,11)
        assert not menu.update(.2,11) and submit.call_count==1
        menu.pending.set_result(True)
        assert menu.update(.21,11)
        menu.pending.set_result(False)
        assert not menu.update(.25,11)
        assert not menu.update(.4,11)
        menu.pending.set_result(True)
        assert menu.update(.45,11)
        assert menu.update(.6,11)
        menu.pending.set_result(None)
        assert menu.update(.65,11)
        assert not menu.update(1.7,11)
        menu.pending.set_result(True)
        assert not menu.update(1.8,12)
finally:
    menu.close()
print("PASS local pause state independent of green flag, bounded polling, timeouts and new process")
