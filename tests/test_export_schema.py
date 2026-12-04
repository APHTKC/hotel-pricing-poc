import ast
from collections import Counter, defaultdict
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import subprocess
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest


SCHEMA_PATH = Path("public/export-schema.json")
ALLOWED_FIELD_TYPES = {"string", "date", "datetime", "integer", "number", "boolean"}
ALLOWED_SCOPE_CATEGORIES = {
    "rate_rows",
    "preaggregated_summary",
    "warehouse_snapshot",
    "schema_view",
}


@pytest.fixture(scope="module")
def export_schema():
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def duplicate_values(values):
    return sorted(value for value, count in Counter(values).items() if count > 1)


def page_csv_columns(path):
    html = path.read_text(encoding="utf-8")
    match = re.search(r"const rateExportColumns=(\[[^\]]+\]);", html)
    assert match, f"Could not find the CSV columns array in {path}"
    return ast.literal_eval(match.group(1))


def test_csv_columns_are_unique_defined_and_match_pages(export_schema):
    csv_columns = export_schema["csv_columns"]
    assert set(csv_columns) == {"latest", "history"}, (
        f"Unexpected csv_columns outputs: {sorted(csv_columns)}"
    )

    definitions = export_schema["field_definitions"]
    pages = {
        "latest": Path("public/index.html"),
        "history": Path("public/history.html"),
    }
    for output, columns in csv_columns.items():
        duplicates = duplicate_values(columns)
        assert not duplicates, f"{output} CSV has duplicate columns: {duplicates}"

        missing = [field for field in columns if field not in definitions]
        assert not missing, (
            f"{output} CSV columns missing field_definitions: {missing}"
        )
        assert columns == page_csv_columns(pages[output]), (
            f"{output} page CSV columns differ from export-schema.json"
        )


def test_field_groups_are_unique_complete_and_non_overlapping(export_schema):
    definitions = export_schema["field_definitions"]
    groups = export_schema["field_groups"]

    group_keys = [group["key"] for group in groups]
    duplicate_keys = duplicate_values(group_keys)
    assert not duplicate_keys, f"Duplicate field_group keys: {duplicate_keys}"

    memberships = defaultdict(list)
    for group in groups:
        for property_name in ("label", "description"):
            localized = group.get(property_name)
            assert isinstance(localized, dict), (
                f"field_group {group['key']!r} {property_name} must be an object"
            )
            assert set(localized) == {"zh", "en", "ja"}, (
                f"field_group {group['key']!r} {property_name} locales must be zh, en, and ja"
            )
            for locale, text in localized.items():
                assert isinstance(text, str) and text.strip(), (
                    f"field_group {group['key']!r} has an empty {locale} {property_name}"
                )
        fields = group["fields"]
        duplicates = duplicate_values(fields)
        assert not duplicates, (
            f"field_group {group['key']!r} has duplicate fields: {duplicates}"
        )
        missing = [field for field in fields if field not in definitions]
        assert not missing, (
            f"field_group {group['key']!r} fields missing definitions: {missing}"
        )
        for field in fields:
            memberships[field].append(group["key"])

    exported_fields = {
        field
        for columns in export_schema["csv_columns"].values()
        for field in columns
    }
    wrong_memberships = {
        field: memberships.get(field, [])
        for field in sorted(exported_fields)
        if len(memberships.get(field, [])) != 1
    }
    assert not wrong_memberships, (
        "CSV fields must belong to exactly one field_group: "
        f"{wrong_memberships}"
    )

    ungrouped_definitions = sorted(set(definitions) - set(memberships))
    assert not ungrouped_definitions, (
        f"field_definitions missing from field_groups: {ungrouped_definitions}"
    )


def test_field_definition_value_contracts(export_schema):
    for field, definition in export_schema["field_definitions"].items():
        field_type = definition.get("type")
        assert field_type in ALLOWED_FIELD_TYPES, (
            f"Field {field!r} has unsupported type {field_type!r}"
        )
        assert type(definition.get("nullable")) is bool, (
            f"Field {field!r} nullable must be a boolean"
        )
        assert type(definition.get("unknown_allowed")) is bool, (
            f"Field {field!r} unknown_allowed must be a boolean"
        )
        descriptions = definition.get("description")
        assert isinstance(descriptions, dict), (
            f"Field {field!r} description must be an object"
        )
        assert set(descriptions) == {"zh", "en", "ja"}, (
            f"Field {field!r} description locales must be zh, en, and ja"
        )
        for locale, text in descriptions.items():
            assert isinstance(text, str) and text.strip(), (
                f"Field {field!r} has an empty {locale} description"
            )


def test_scope_keys_are_unique_and_described(export_schema):
    scopes = export_schema["scopes"]
    scope_keys = [scope.get("key") for scope in scopes]
    duplicate_keys = duplicate_values(scope_keys)
    assert not duplicate_keys, f"Duplicate scope keys: {duplicate_keys}"

    for index, scope in enumerate(scopes):
        assert isinstance(scope.get("key"), str) and scope["key"].strip(), (
            f"Scope at index {index} has an invalid key: {scope.get('key')!r}"
        )
        assert isinstance(scope.get("applies_to"), str) and scope["applies_to"].strip(), (
            f"Scope {scope['key']!r} has an invalid applies_to description"
        )
        assert scope.get("category") in ALLOWED_SCOPE_CATEGORIES, (
            f"Scope {scope['key']!r} has invalid category {scope.get('category')!r}"
        )
        assert isinstance(scope.get("contains_hotel_rate_rows"), bool), (
            f"Scope {scope['key']!r} contains_hotel_rate_rows must be boolean"
        )
        if scope["category"] == "rate_rows":
            assert scope["contains_hotel_rate_rows"] is True
        else:
            assert scope["contains_hotel_rate_rows"] is False
        descriptions = scope.get("description")
        assert isinstance(descriptions, dict), (
            f"Scope {scope['key']!r} description must be an object"
        )
        assert set(descriptions) == {"zh", "en", "ja"}, (
            f"Scope {scope['key']!r} description locales must be zh, en, and ja"
        )
        for locale, text in descriptions.items():
            assert isinstance(text, str) and text.strip(), (
                f"Scope {scope['key']!r} has an empty {locale} description"
            )

    assert {
        "filtered_field_dictionary",
        "single_field_definition",
        "single_scope_definition",
    } <= set(scope_keys)

    semantics = export_schema["scope_semantics"]
    assert set(semantics["categories"]) == ALLOWED_SCOPE_CATEGORIES
    assert set(semantics["contains_hotel_rate_rows"]) == {"true", "false"}
    for labels in [
        *semantics["categories"].values(),
        *semantics["contains_hotel_rate_rows"].values(),
    ]:
        assert set(labels) == {"zh", "en", "ja"}
        assert all(isinstance(text, str) and text.strip() for text in labels.values())


def test_dictionary_payload_scopes_are_registered(export_schema):
    html = Path("public/export-schema.html").read_text(encoding="utf-8")
    registered = {scope["key"] for scope in export_schema["scopes"]}
    payload_scope_keys = set(
        re.findall(r"scope:\{key:'([^']+)'", html)
    )
    assert payload_scope_keys <= registered, (
        f"Dictionary payload scopes missing from export-schema.json: "
        f"{sorted(payload_scope_keys - registered)}"
    )


def test_search_examples_exist_in_each_tax_description_locale(export_schema):
    descriptions = export_schema["field_definitions"]["tax_inclusion"]["description"]
    assert "僅有總價" in descriptions["zh"]
    assert "total price" in descriptions["en"]
    assert "総額" in descriptions["ja"]


def test_excel_export_preserves_numbers_identifiers_and_formula_like_text():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required to generate the browser workbook")
    script = """
import {readFileSync} from 'node:fs';
const source = readFileSync('public/assets/js/xlsx.js').toString('base64');
const {rateWorkbook, XLSX_MIME} = await import('data:text/javascript;base64,' + source);
const columns = ['hotel_name_display','total_price','source_property_id','breakfast_included','tax'];
const rows = [{hotel_name_display:'=1+2 台北 & <旅館>',total_price:'29700.50',
    source_property_id:'00012',breakfast_included:false,tax:null}];
const output = rateWorkbook(columns, rows);
if (output.type !== XLSX_MIME) throw new Error('Unexpected workbook MIME');
process.stdout.write(new Uint8Array(await output.arrayBuffer()));
"""
    workbook = subprocess.check_output(
        [node, "--input-type=module", "-"], input=script.encode("utf-8"),
    )
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with ZipFile(BytesIO(workbook)) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == {
            "[Content_Types].xml", "_rels/.rels", "xl/workbook.xml",
            "xl/_rels/workbook.xml.rels", "xl/worksheets/sheet1.xml",
        }
        sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    assert sheet.find("s:autoFilter", ns).get("ref") == "A1:E2"
    cells = {cell.get("r"): cell for cell in sheet.findall(".//s:c", ns)}
    assert cells["A2"].get("t") == "inlineStr"
    assert cells["A2"].findtext("s:is/s:t", namespaces=ns) == "=1+2 台北 & <旅館>"
    assert cells["A2"].find("s:f", ns) is None
    assert float(cells["B2"].findtext("s:v", namespaces=ns)) == 29700.5
    assert cells["C2"].findtext("s:is/s:t", namespaces=ns) == "00012"
    assert cells["D2"].get("t") == "b"
    assert cells["D2"].findtext("s:v", namespaces=ns) == "0"
    assert "E2" not in cells
