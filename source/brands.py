"""Resolve manufacturer marks at runtime from the user's local LMU UI package."""
import os
import re
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile, BadZipFile
from PySide6.QtGui import QImage

BRANDS=("ADESS","Alpine","Aston Martin","BMW","Cadillac","Chevrolet","Corvette",
        "Duqueine","Ferrari","Ford","Genesis","Ginetta","Glickenhaus",
        "Isotta Fraschini","Lamborghini","Lexus","Ligier","McLaren","Mercedes-AMG",
        "Oreca","Peugeot","Porsche","Toyota","Vanwall")
ALIASES=(("chevrolet corvette","Corvette"),("mercedes","Mercedes-AMG"),
         ("scg","Glickenhaus"),("sgc","Glickenhaus"),("vandervell","Vanwall"),
         ("isotta","Isotta Fraschini"),("911 gt3","Porsche"))

@lru_cache(128)
def manufacturer(model):
    model=model.decode("utf8","ignore").lower().replace("_"," ").strip()
    for prefix,brand in ALIASES:
        if model.startswith(prefix):
            return brand
    return next((brand for brand in BRANDS if model.startswith(brand.lower())),"")


def installed_ui():
    roots=[Path(os.environ.get("ProgramFiles(x86)",r"C:\Program Files (x86)"))/"Steam"]
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Valve\Steam") as key:
            roots.insert(0,Path(winreg.QueryValueEx(key,"SteamPath")[0]))
    except (OSError,ImportError):
        pass
    for root in tuple(roots):
        try:
            vdf=(root/"steamapps/libraryfolders.vdf").read_text("utf8",errors="replace")
            roots.extend(Path(s.replace("\\\\","\\")) for s in re.findall(r'"path"\s*"([^"]+)"',vdf))
        except OSError:
            continue
    for root in dict.fromkeys(roots):
        package=root/"steamapps/common/Le Mans Ultimate/Bin/UI.zip"
        if package.is_file():
            return package


@lru_cache(1)
def logos():
    # Decode once. No game files are changed or stored with the executable.
    images={}
    package=installed_ui()
    if package:
        try:
            with ZipFile(package) as archive:
                for brand in BRANDS:
                    try:
                        name=f"start/images/manufacturer/webp/64/Brand={brand}.webp"
                        if archive.getinfo(name).file_size>262144:
                            continue
                        image=QImage.fromData(archive.read(name),"webp")
                        if not image.isNull():
                            images[brand]=image
                    except (KeyError,BadZipFile,RuntimeError):
                        continue
        except (OSError,BadZipFile):
            pass
    return images
