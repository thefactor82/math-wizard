"""Formattazione e parsing delle righe del log sessioni, senza GUI né font reali."""

from conftest import load_app

MW = load_app()


class _FakeFont:
    """Font fittizio: 10 px per carattere, altezza pari alla dimensione."""

    def __init__(self, size):
        self.size_in_px = size

    def size(self, text):
        return len(text) * self.size_in_px, self.size_in_px


def _make_font(size):
    return _FakeFont(size)


def test_parse_session_line_mappa_tutte_le_colonne_tabellari():
    line = (
        "2026-12-29 16:49 | Storia | Addizione | Corrette: 19 | Sbagliate: 1 "
        "| Domande: 20/20 | Livello: 3/10 | Tempo medio: 6.7s | Tempo totale: 2m 13s "
        "| Dettagli extra | Errori: 2+3=6"
    )
    fields = MW.parse_session_line(line)
    assert fields == {
        "Data/Ora": "2026-12-29 16:49",
        "Modalità": "Storia",
        "Operazione": "Addizione",
        "C/S": "19/1",
        "Dom./Liv.": "20/20",
        "T. medio": "6.7s",
        "T. tot.": "2m 13s",
        "Dettagli": "Liv: 3/10 | Dettagli extra",
        "Errori": "2+3=6",
    }


def test_parse_session_line_gestisce_righe_parziali_e_vuote():
    fields = MW.parse_session_line("2026-12-29 16:49 | Allenamento")
    assert fields["Data/Ora"] == "2026-12-29 16:49"
    assert fields["Modalità"] == "Allenamento"
    assert all(v == "" for k, v in fields.items() if k not in ("Data/Ora", "Modalità"))
    assert MW.parse_session_line("") == {h: "" for h in MW.SESSION_LOG_HEADERS}


def test_fit_session_line_sceglie_la_dimensione_massima_che_sta():
    text = "a" * 40  # 400 px a 10 px/carattere
    font, shown = MW.fit_session_line(text, 1000, _make_font, max_size=20, min_size=12)
    assert font.size_in_px == 20
    assert shown == text


def test_fit_session_line_riduce_la_dimensione_se_necessario():
    text = "a" * 40  # 800 px a 20, 720 px a 18, 480 px a 12
    font, shown = MW.fit_session_line(text, 740, _make_font, max_size=20, min_size=12)
    assert font.size_in_px == 18
    assert shown == text


def test_fit_session_line_tronca_con_puntini_sotto_il_minimo():
    text = "a" * 40  # 240 px a 12, supera 100 px
    font, shown = MW.fit_session_line(text, 100, _make_font, max_size=20, min_size=12)
    assert font.size_in_px == 12
    assert shown.endswith("...")
    assert font.size(shown)[0] <= 100
    assert shown.startswith("aaaa")


def test_fit_session_line_con_testo_vuoto():
    font, shown = MW.fit_session_line("", 10, _make_font, max_size=20, min_size=12)
    assert font.size_in_px == 20
    assert shown == ""
