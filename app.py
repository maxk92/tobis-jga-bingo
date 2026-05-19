import csv
import hashlib
import hmac
import pathlib
import streamlit as st

import logic
import sheets

DATA = pathlib.Path(__file__).parent / "data"

st.set_page_config(
    page_title="Bingo",
    page_icon="🎱",
    layout="centered",
    initial_sidebar_state="collapsed",
)

CSS = """
<style>
/* Kompaktes Layout für Mobilgeräte */
#MainMenu, footer, header {visibility: hidden;}
.block-container {
    padding-top: 1rem !important;
    padding-bottom: 0.5rem !important;
    padding-left: 0.75rem !important;
    padding-right: 0.75rem !important;
    max-width: 480px;
}

/* Login-Raster: Spalten nie umbrechen */
[data-testid="stHorizontalBlock"] {
    flex-wrap: nowrap !important;
}
[data-testid="stColumn"] {
    flex: 1 1 0 !important;
    min-width: 0 !important;
}

/* Login-Buttons: quadratisch */
[data-testid="stColumn"] [data-testid="stButton"] {
    width: 100% !important;
}
[data-testid="stColumn"] [data-testid="stButton"] button {
    width: 100% !important;
    aspect-ratio: 1 / 1 !important;
    white-space: normal !important;
    word-break: break-word !important;
    font-size: clamp(0.6rem, 3.5vw, 0.85rem) !important;
    line-height: 1.25 !important;
    padding: 4px !important;
    border-radius: 8px !important;
    overflow: hidden !important;
    display: -webkit-box !important;
    -webkit-line-clamp: 4 !important;
    -webkit-box-orient: vertical !important;
}

/* Login: Sonderspieler-Kachel – gleiche Höhe wie 2er-Raster-Buttons */
[data-testid="stMarkdown"]:has(.special-player-marker) + [data-testid="stButton"] button,
.element-container:has(.special-player-marker) + .element-container button {
    border: 3px solid #FFD700 !important;
    box-shadow: 0 0 12px rgba(255, 215, 0, 0.5) !important;
    font-size: 1.15rem !important;
    font-weight: 700 !important;
    width: 100% !important;
    /* Höhe ≈ aspect-ratio 1:1 einer halben Spaltenbreite */
    min-height: calc((min(100vw, 480px) - 2rem) / 2) !important;
    white-space: normal !important;
}

/* Modal-Titel */
.modal-title {
    font-size: 1.4rem;
    font-weight: 700;
    line-height: 1.4;
    margin-bottom: 1rem;
}
</style>
"""


def _check_password(name: str, pw: str) -> bool:
    stored = st.secrets.get("passwords", {}).get(name)
    if stored is None:
        return False
    return hmac.compare_digest(stored.strip(), pw.strip())


def _make_token(name: str) -> str:
    secret = st.secrets.get("auth", {}).get("secret", "fallback-secret")
    return hmac.new(secret.encode(), name.encode(), hashlib.sha256).hexdigest()


def _verify_token(name: str, token: str) -> bool:
    return hmac.compare_digest(_make_token(name), token)


def _load_lines(path: pathlib.Path) -> list[str]:
    return [l.strip() for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _load_csv_column(path: pathlib.Path) -> list[str]:
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        return [row["Feld"].strip() for row in reader if row["Feld"].strip()]


def _load_data():
    spieler = _load_lines(DATA / "spieler.txt")
    sonderspieler_lines = _load_lines(DATA / "sonderspieler.txt")
    sonderspieler = sonderspieler_lines[0] if sonderspieler_lines else ""
    normal_fields = _load_csv_column(DATA / "felder_normal.csv")
    special_fields = _load_csv_column(DATA / "felder_special.csv")
    # Sonderspieler in die Gesamtliste aufnehmen, falls noch nicht vorhanden
    alle_spieler = spieler + ([sonderspieler] if sonderspieler and sonderspieler not in spieler else [])
    return alle_spieler, sonderspieler, normal_fields, special_fields


def _initialize_players() -> None:
    alle_spieler, sonderspieler, normal_fields, special_fields = _load_data()
    existing = sheets.get_all_names()
    for name in alle_spieler:
        if name not in existing:
            is_special = name == sonderspieler
            fields = logic.assign_card(normal_fields, special_fields, is_special)
            sheets.save_player(name, is_special, fields, [False] * 9)
    sheets.initialize_felder_sheet(normal_fields + special_fields)


@st.dialog(" ")
def _field_modal(idx: int):
    field_text = st.session_state.fields[idx]
    is_checked = st.session_state.checked[idx]

    st.markdown(f"<div class='modal-title'>{field_text}</div>", unsafe_allow_html=True)

    if not is_checked:
        if st.button("✓ Feld streichen", type="primary", use_container_width=True):
            _toggle_field(idx, True)
            st.rerun()
    else:
        if "confirm_uncheck" not in st.session_state:
            st.session_state.confirm_uncheck = False

        if not st.session_state.confirm_uncheck:
            if st.button("↩ Streichen rückgängig machen", use_container_width=True):
                st.session_state.confirm_uncheck = True
                st.rerun()
        else:
            st.warning("Sicher, dass du dieses Feld wieder öffnen möchtest?")
            col1, col2 = st.columns(2)
            with col1:
                if st.button("Ja, rückgängig", type="primary", use_container_width=True):
                    _toggle_field(idx, False)
                    st.session_state.pop("confirm_uncheck", None)
                    st.rerun()
            with col2:
                if st.button("Abbrechen", use_container_width=True):
                    st.session_state.confirm_uncheck = False
                    st.rerun()



def _toggle_field(idx: int, new_state: bool):
    st.session_state.checked[idx] = new_state
    sheets.save_progress(st.session_state.player_name, st.session_state.checked)
    if new_state:
        sheets.mark_field_checked_globally(st.session_state.fields[idx])

    current_wins = set(logic.check_wins(st.session_state.checked))
    new_wins = current_wins - st.session_state.announced_lines

    for line in new_wins:
        label = logic.LINE_LABELS.get(line, "Bingo-Linie")
        if line == frozenset(range(9)):
            st.session_state.pending_full_bingo = True
        else:
            st.session_state.pending_toasts.append(f"🎉 {label} abgeschlossen!")

    if not new_state:
        lost_wins = st.session_state.announced_lines - current_wins
        st.session_state.announced_lines -= lost_wins
    else:
        st.session_state.announced_lines.update(new_wins)


def _do_login(name: str):
    player_data = sheets.load_player(name)
    if player_data is None:
        st.error("Spieler nicht gefunden. Bitte App neu starten.")
        st.stop()
    st.session_state.player_name = name
    st.session_state.fields = player_data["fields"]
    st.session_state.checked = player_data["checked"]
    st.session_state.announced_lines = set(logic.check_wins(player_data["checked"]))
    st.session_state.pending_toasts = []
    st.session_state.pending_full_bingo = False
    st.query_params["player"] = name
    st.rerun()


@st.dialog("Spiel zurücksetzen")
def _reset_dialog():
    pw = st.text_input("Admin-Passwort", type="password", key="reset_pw_input")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Zurücksetzen", type="primary", use_container_width=True):
            if _check_password("Mac", pw):
                with st.spinner("Wird zurückgesetzt …"):
                    sheets.reset_all_progress()
                st.session_state.players_initialized = False
                st.rerun()
            else:
                st.error("Falsches Passwort.")
    with col2:
        if st.button("Abbrechen", use_container_width=True):
            st.rerun()


@st.dialog("Anmelden")
def _password_dialog(name: str):
    st.write(f"Passwort für **{name}**")
    pw = st.text_input("Passwort", type="password", key="pw_input")
    remember = st.checkbox("Angemeldet bleiben", value=True)

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Anmelden", type="primary", use_container_width=True):
            if _check_password(name, pw):
                if remember:
                    st.query_params["token"] = _make_token(name)
                elif "token" in st.query_params:
                    del st.query_params["token"]
                st.session_state.pop("pending_login", None)
                _do_login(name)
            else:
                st.error("Falsches Passwort.")
    with col2:
        if st.button("Abbrechen", use_container_width=True):
            st.session_state.pop("pending_login", None)
            st.rerun()


def _show_login():
    alle_spieler, sonderspieler, _, _ = _load_data()
    normale_spieler = [s for s in alle_spieler if s != sonderspieler]

    st.title("🎱 Bingo")
    st.subheader("Wähle deinen Namen")

    # Sonderspieler: volle Breite, goldener Rand, Kronen
    st.markdown('<span class="special-player-marker"></span>', unsafe_allow_html=True)
    if st.button(f"👑 {sonderspieler} 👑", key=f"login_{sonderspieler}", use_container_width=True):
        st.session_state.pending_login = sonderspieler
        st.rerun()

    # Normalspieler: 2er-Raster
    rows = [normale_spieler[i : i + 2] for i in range(0, len(normale_spieler), 2)]
    for row_names in rows:
        cols = st.columns(2)
        for col, name in zip(cols, row_names):
            with col:
                if st.button(name, key=f"login_{name}", use_container_width=True):
                    st.session_state.pending_login = name
                    st.rerun()

    st.divider()
    if st.button("🔄 Spiel zurücksetzen", use_container_width=True):
        st.session_state.show_reset_dialog = True
        st.rerun()


def _show_game():
    name = st.session_state.player_name
    fields = st.session_state.fields
    checked = st.session_state.checked

    for msg in st.session_state.get("pending_toasts", []):
        st.toast(msg)
    st.session_state.pending_toasts = []

    if st.session_state.get("pending_full_bingo"):
        st.session_state.pending_full_bingo = False
        st.balloons()
        st.success("🎊 BINGO – Volles Feld! Herzlichen Glückwunsch!", icon="🏆")
        st.session_state.announced_lines.add(frozenset(range(9)))

    col_left, col_right = st.columns([3, 1])
    with col_left:
        st.markdown(f"### Hallo, {name}!")
    with col_right:
        if st.button("Abmelden", use_container_width=True):
            for key in ["player_name", "fields", "checked", "announced_lines",
                        "pending_toasts", "pending_full_bingo", "confirm_uncheck"]:
                st.session_state.pop(key, None)
            st.query_params.clear()
            st.rerun()

    checked_count = sum(checked)
    st.caption(f"{checked_count} von 9 Feldern abgehakt")

    for row in range(3):
        cols = st.columns(3, gap="small")
        for col_idx, col in enumerate(cols):
            idx = row * 3 + col_idx
            label = f"✓ {fields[idx]}" if checked[idx] else fields[idx]
            with col:
                if st.button(
                    label,
                    key=f"field_{idx}",
                    type="primary" if checked[idx] else "secondary",
                    use_container_width=True,
                ):
                    st.session_state.open_modal = idx

    if "open_modal" in st.session_state:
        idx = st.session_state.pop("open_modal")
        _field_modal(idx)


def main():
    st.markdown(CSS, unsafe_allow_html=True)

    if "player_name" not in st.session_state:
        st.session_state.player_name = None
    if "pending_toasts" not in st.session_state:
        st.session_state.pending_toasts = []
    if "pending_full_bingo" not in st.session_state:
        st.session_state.pending_full_bingo = False

    if not st.session_state.get("players_initialized"):
        with st.spinner("Spiel wird vorbereitet …"):
            try:
                _initialize_players()
                st.session_state.players_initialized = True
            except Exception as e:
                st.error(f"Verbindungsfehler: {e}\n\nBitte Seite neu laden.")
                st.stop()

    if st.session_state.player_name is None:
        saved_player = st.query_params.get("player")
        saved_token = st.query_params.get("token")
        if saved_player and saved_token and _verify_token(saved_player, saved_token):
            _do_login(saved_player)
        elif saved_player and "pending_login" not in st.session_state:
            st.session_state.pending_login = saved_player

    if st.session_state.player_name is None:
        _show_login()
        if st.session_state.get("pending_login"):
            _password_dialog(st.session_state.pending_login)
        elif st.session_state.pop("show_reset_dialog", False):
            _reset_dialog()
    else:
        _show_game()


main()
