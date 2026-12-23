import json

from app.ledger_demo import CONFIG, NOW, seed
from app.ledger_export import collect, encode
from app.ledger_metrics import dividend


def test_projection(conn):
    seed(conn)
    s = json.loads(encode(collect(conn, CONFIG, NOW)))
    assert dividend(s["trials"])["net"] == 75
    assert s["options"][0]["topic"] == "reporting"
