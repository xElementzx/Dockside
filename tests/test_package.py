import zipfile

import pytest

import package


def test_zip_has_the_addon_and_its_licences(tmp_path):
    path = package.build(tmp_path)
    assert path.name == f"Dockside-{package.version()}.zip"
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        assert z.testzip() is None
        toc = z.read("Dockside/Dockside.toc").decode()
    assert {"Dockside/LICENSE", "Dockside/CREDITS.md", "Dockside/Media/Boat.tga"} <= names
    assert {"Dockside/" + line for line in toc.splitlines() if line.endswith(".lua")} <= names
    assert all(name.startswith("Dockside/") for name in names)


def test_tag_must_match_the_version():
    package.check_tag("v" + package.version())
    with pytest.raises(SystemExit):
        package.check_tag("v0.0.1")
