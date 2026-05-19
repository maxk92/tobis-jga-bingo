import streamlit as st
import gspread
from google.oauth2.service_account import Credentials

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

# name, is_special, count, then interleaved f0/c0 … f8/c8
BINGO_HEADER = (
    ["name", "is_special", "count"]
    + [col for i in range(9) for col in [f"f{i}", f"c{i}"]]
)

FELDER_HEADER = ["Feld", "abgestrichen"]


@st.cache_resource
def _get_worksheets():
    info = dict(st.secrets["gcp_service_account"])
    info["private_key"] = info["private_key"].replace("\\n", "\n")
    creds = Credentials.from_service_account_info(info, scopes=SCOPES)
    client = gspread.authorize(creds)
    spreadsheet = client.open_by_key(st.secrets["sheets"]["spreadsheet_id"])

    # Bingo-Sheet: bei falschem Header komplett neu aufsetzen
    try:
        ws_bingo = spreadsheet.worksheet("Bingo")
        if ws_bingo.row_values(1) != BINGO_HEADER:
            ws_bingo.clear()
            ws_bingo.append_row(BINGO_HEADER)
    except gspread.WorksheetNotFound:
        ws_bingo = spreadsheet.add_worksheet(title="Bingo", rows=50, cols=len(BINGO_HEADER))
        ws_bingo.append_row(BINGO_HEADER)

    # Felder-Sheet
    try:
        ws_felder = spreadsheet.worksheet("Felder")
    except gspread.WorksheetNotFound:
        ws_felder = spreadsheet.add_worksheet(title="Felder", rows=100, cols=2)
        ws_felder.append_row(FELDER_HEADER)

    return ws_bingo, ws_felder


def get_worksheet():
    return _get_worksheets()[0]


def get_felder_worksheet():
    return _get_worksheets()[1]


def _all_rows() -> list[dict]:
    return get_worksheet().get_all_records()


def get_all_names() -> set[str]:
    return {str(row.get("name")) for row in _all_rows()}


def load_player(name: str) -> dict | None:
    for row in _all_rows():
        if row.get("name") == name:
            fields = [str(row.get(f"f{i}", "")) for i in range(9)]
            checked = [str(row.get(f"c{i}", "0")) == "1" for i in range(9)]
            is_special = str(row.get("is_special", "FALSE")).upper() == "TRUE"
            return {"is_special": is_special, "fields": fields, "checked": checked}
    return None


def save_player(name: str, is_special: bool, fields: list[str], checked: list[bool]) -> None:
    ws = get_worksheet()
    count = sum(checked)
    row = (
        [name, str(is_special).upper(), count]
        + [val for i in range(9) for val in [fields[i], "1" if checked[i] else "0"]]
    )
    ws.append_row(row)


def save_progress(name: str, checked: list[bool]) -> None:
    ws = get_worksheet()
    records = ws.get_all_records()
    for i, row in enumerate(records):
        if row.get("name") == name:
            sheet_row = i + 2  # 1-based + header offset
            count = sum(checked)
            updates = [{"range": f"C{sheet_row}", "values": [[count]]}]
            for j in range(9):
                col_1based = BINGO_HEADER.index(f"c{j}") + 1
                updates.append({
                    "range": f"{_col_letter(col_1based)}{sheet_row}",
                    "values": [["1" if checked[j] else "0"]],
                })
            ws.batch_update(updates)
            return


def initialize_felder_sheet(all_fields: list[str]) -> None:
    ws = get_felder_worksheet()
    existing = ws.get_all_values()
    if len(existing) <= 1:  # nur Header oder leer
        if all_fields:
            ws.append_rows([[f, ""] for f in all_fields])


def mark_field_checked_globally(field_text: str) -> None:
    ws = get_felder_worksheet()
    values = ws.get_all_values()
    for i, row_vals in enumerate(values[1:], start=2):
        if row_vals and row_vals[0] == field_text:
            if len(row_vals) < 2 or row_vals[1] != "X":
                ws.update_cell(i, 2, "X")
            return


def reset_all_progress() -> None:
    ws_bingo = get_worksheet()
    ws_felder = get_felder_worksheet()

    records = ws_bingo.get_all_records()
    updates = []
    for i, row in enumerate(records):
        sheet_row = i + 2
        updates.append({"range": f"C{sheet_row}", "values": [[0]]})
        for j in range(9):
            col = _col_letter(BINGO_HEADER.index(f"c{j}") + 1)
            updates.append({"range": f"{col}{sheet_row}", "values": [["0"]]})
    if updates:
        ws_bingo.batch_update(updates)

    felder_values = ws_felder.get_all_values()
    if len(felder_values) > 1:
        ws_felder.batch_update([{
            "range": f"B2:B{len(felder_values)}",
            "values": [[""] for _ in range(len(felder_values) - 1)],
        }])


def _col_letter(n: int) -> str:
    result = ""
    while n > 0:
        n, remainder = divmod(n - 1, 26)
        result = chr(65 + remainder) + result
    return result
