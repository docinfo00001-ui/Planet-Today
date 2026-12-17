import sqlite3
from scripts.container_healthcheck import check_health

def test_health_probe_checks_http_and_database(tmp_path, monkeypatch):
    database=tmp_path/"health.sqlite3"
    with sqlite3.connect(database) as db:
        db.execute("CREATE TABLE health_probe(id INTEGER)")
    class Response:
        status=200
        def __enter__(self): return self
        def __exit__(self,*args): return False
    monkeypatch.setattr("scripts.container_healthcheck.urlopen",lambda *args,**kwargs: Response())
    assert check_health(str(database)) is True

def test_health_probe_fails_when_http_is_unavailable(tmp_path, monkeypatch):
    database=tmp_path/"health.sqlite3"
    with sqlite3.connect(database): pass
    def fail(*args,**kwargs): raise OSError("offline")
    monkeypatch.setattr("scripts.container_healthcheck.urlopen",fail)
    assert check_health(str(database)) is False
