import ast
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest


def test_home_places_exports_in_a_collapsed_menu_beside_the_rate_stamp():
    html = Path("public/index.html").read_text(encoding="utf-8")
    header = html.split("<header>", 1)[1].split("</header>", 1)[0]
    main = html.split("<main>", 1)[1].split("</main>", 1)[0]

    assert '<div class="locale-controls">' in header
    assert header.count('class="locale-control"') == 2
    assert '<nav class="section-nav"' in main
    assert '<section class="data-tools"' not in main
    css = Path("public/assets/css/header-tools.css").read_text(encoding="utf-8")
    assert ".export-controls{display:grid;grid-template-columns:minmax(0,1fr)" in css
    assert ".export-controls{grid-template-columns:repeat(" not in html
    assert '<div class="header-utilities"><div class="stamp" id="updated">' in header
    assert '<details class="header-export" id="headerExport"><summary data-i18n="downloadData">' in header
    assert 'aria-label="資料匯出與列印"' in header
    for control in ("exportJson", "exportExcel", "exportCsv", "exportPdf", "exportScopeStatus"):
        assert f'id="{control}"' in header
    assert 'data-i18n="historyPage">歷史房價分析</strong>' in main
    assert 'data-i18n="historyNavHint">長期趨勢與提前訂房曲線</small>' in main


def test_history_uses_the_same_primary_navigation_and_separate_locale_controls():
    html = Path("public/history.html").read_text(encoding="utf-8")

    assert html.count('class="locale-control"') == 2
    assert '<nav class="section-nav"' in html
    assert '<span class="active"><b class="nav-index">02</b>' in html


def test_history_supports_average_and_median_analysis():
    html = Path("public/history.html").read_text(encoding="utf-8")

    assert 'id="average"' in html
    assert 'id="metricMode"' in html
    assert '<option value="average"' in html
    assert '<option value="median"' in html
    assert "import { average, median, roomSizeBand, formatMoney }" in html


def test_history_has_visible_export_tools():
    html = Path("public/history.html").read_text(encoding="utf-8")

    assert '<section class="data-tools"' in html
    assert 'id="exportJson"' in html
    assert 'id="exportExcel"' in html
    assert 'id="exportPdf"' in html
    assert 'id="exportA4Pdf"' in html
    assert html.count('id="exportA4Pdf"') == 1
    assert "function exportHistoryJson()" in html
    assert "function exportHistoryExcel()" in html
    assert "function historyWarehouseSnapshot()" in html
    assert "function historyDetailScope(rows)" in html
    assert "function historyExportScopes(rows)" in html
    assert 'id="exportScopeStatus"' in html
    assert 'role="status" aria-live="polite"' in html
    assert "function updateExportScopeStatus(rows)" in html
    assert "function historyExportButtons()" in html
    assert "function updateHistoryExportAvailability()" in html
    assert "function setHistoryExportBusy(busy)" in html
    assert "async function withHistoryExport(callback)" in html
    assert html.count('disabled aria-describedby="exportScopeStatus"') == 3
    assert "button.setAttribute('aria-busy','true')" in html
    assert "button.removeAttribute('aria-busy')" in html
    assert "if(!rows.length)" in html
    assert "目前篩選條件沒有可匯出的明細資料。" in html
    assert "No detail rows match the current filters." in html
    assert "現在の絞り込み条件に一致する明細データはありません。" in html
    assert "匯出範圍：請先選擇飯店" in html
    assert "Export scope: select a hotel first" in html
    assert "出力範囲：先にホテルを選択してください" in html
    assert ".export-controls button:disabled" in Path("public/assets/css/header-tools.css").read_text(encoding="utf-8")
    assert "updateExportScopeStatus(valid)" in html
    assert "status.dataset.state='pending'" in html
    assert "status.dataset.state='ready'" in html
    assert "filtered_rows.toLocaleString(locale[lang])" in html
    assert "匯出範圍：尚未載入明細" in html
    assert "Export scope: details not loaded" in html
    assert "出力範囲：明細未読み込み" in html
    assert ".export-scope-status.is-ready" in Path("public/assets/css/header-tools.css").read_text(encoding="utf-8")
    assert "overflow-wrap:anywhere" in html
    assert "mode:'selected_month_hotel_details'" in html
    assert "filtered_rows:rows.length" in html
    assert "function historyExportStem()" in html
    assert "taiwan-hotel-rate-history-${month}-${hotel}-${date}" in html
    assert "detail_scope:scope" in html
    assert "export_schema_version:'1.1'" in html
    assert "export_scopes:historyExportScopes(rows)" in html
    assert "'selected_month_hotel_filtered_rows'" in html
    assert "'selected_year_hotel_filtered_rows'" in html
    assert "scope:'warehouse_all_history_preaggregated'" in html
    assert "scope:'warehouse_all_history_snapshot'" in html
    assert "所選明細＋資料範圍" in html
    assert "Details + scope metadata" in html
    assert "明細＋範囲メタデータ" in html
    assert "全歷史資料的預先彙總週報，不受目前明細篩選影響" in html
    assert "Preaggregated weekly digest for all history" in html
    assert "全履歴ウェアハウスの品質スナップショット" in html
    assert "month:scope.month" in html
    assert "warehouse_snapshot:historyWarehouseSnapshot()" in html
    assert "scope:'warehouse_all_history'" in html
    assert "weekly_digest:historySummary?.weekly_digest||null" in html
    assert "先載入所選期間與飯店明細，再輸出目前篩選結果" in html
    assert "Load the selected period and hotel details before exporting the filtered result" in html
    assert "選択した期間・ホテルの明細を読み込んでから" in html
    assert "loadJson('./data/warehouse_quality.json')" in html
    assert 'id="historyWarehouseQuality"' in html
    assert 'data-quality-scope="warehouse_all_history"' in html
    assert "function renderHistoryWarehouseQuality()" in html
    assert 'src="./assets/js/print-report.js"' in html
    for column in (
        "run_id",
        "room_type_code",
        "stable_room_type_id",
        "tax_inclusion",
        "cancellation_policy",
        "cancellation_class",
        "cancellation_deadline",
        "comparison_status",
        "strict_parity_eligible",
        "comparison_key",
        "source_url",
    ):
        assert f"'{column}'" in html
    header, main = html.split("</header>", 1)
    assert '<details class="header-export" id="headerExport"><summary data-i18n="downloadData">' in header
    assert '<section class="data-tools"' in header
    assert '<section class="data-tools"' not in main
    assert ".export-controls{grid-template-columns:repeat(" not in html


@pytest.mark.parametrize("page", ["hotels.html", "map.html", "history-events.html"])
def test_comparison_map_and_event_pages_share_the_header_print_button(page):
    html = (Path("public") / page).read_text(encoding="utf-8")
    header = html.split("</header>", 1)[0]

    assert 'href="./assets/css/header-tools.css"' in html
    assert 'src="./assets/js/header-tools.js" defer' in html
    assert '<button class="header-print" type="button" data-page-print' in header
    assert 'class="header-export"' not in header


def test_csv_exports_share_a_spreadsheet_safe_serializer():
    index = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")
    serializer = Path("public/assets/js/csv.js").read_text(encoding="utf-8")

    for html in (index, history):
        assert "import { csvTable } from './assets/js/csv.js';" in html
        assert "csvTable(rateExportColumns,rows)" in html
        assert "'\\ufeff'" in html
        assert "text/csv;charset=utf-8" in html

    assert "const FORMULA_PREFIX = /^[=+\\-@]/;" in serializer
    assert "if (value === null || value === undefined) return '';" in serializer
    assert "if (typeof value === 'number') return Number.isFinite(value) ? String(value) : '';" in serializer
    assert "if (typeof value === 'boolean') return value ? 'true' : 'false';" in serializer
    assert "if (FORMULA_PREFIX.test(text)) text = `'${text}`;" in serializer
    assert "text.replace(/\"/g, '\"\"')" in serializer
    assert "].join('\\r\\n');" in serializer


def test_latest_exports_prevent_duplicates_and_skip_empty_files():
    html = Path("public/index.html").read_text(encoding="utf-8")

    assert html.count('aria-describedby="exportScopeStatus notice"') == 3
    assert 'id="notice" role="status" aria-live="polite"' in html
    assert "function latestExportButtons()" in html
    assert "return['exportJson','exportExcel','exportCsv']" in html
    assert "function setLatestExportBusy(busy)" in html
    assert "button.setAttribute('aria-busy','true')" in html
    assert "button.removeAttribute('aria-busy')" in html
    assert "async function withLatestExport(callback)" in html
    assert "if(!rows.length)" in html
    assert "目前篩選條件沒有可匯出的最新房價資料。" in html
    assert "No latest rate rows match the current filters." in html
    assert "現在の絞り込み条件に一致する最新料金データはありません。" in html
    assert ".export-controls button:disabled" in Path("public/assets/css/header-tools.css").read_text(encoding="utf-8")
    assert "async function exportJson(){return withLatestExport" in html
    assert "async function exportExcel(){return withLatestExport" in html


def test_latest_json_export_describes_its_filtered_batch_scope():
    html = Path("public/index.html").read_text(encoding="utf-8")

    assert "function latestExportScope(rows)" in html
    assert "scope:'latest_filtered_rows'" in html
    assert "filtered_rows:rows.length" in html
    assert "latest_queried_at:latestFilteredQuery(rows)" in html
    assert "run_id_summary:{count:runIds.length,values:runIds}" in html
    assert "export_schema_version:'1.1'" in html
    assert "export_scope:latestExportScope(rows)" in html
    assert "最新篩選資料＋範圍" in html
    assert "Latest filtered data + scope" in html
    assert "最新絞り込みデータ＋範囲" in html
    assert "不是完整歷史倉庫" in html
    assert "not the full historical warehouse" in html
    assert "全履歴ウェアハウスではありません" in html


def test_latest_page_shows_a_live_trilingual_export_scope():
    html = Path("public/index.html").read_text(encoding="utf-8")

    assert 'id="exportScopeStatus" role="status" aria-live="polite"' in html
    assert html.count('aria-describedby="exportScopeStatus notice"') == 3
    assert "function updateLatestExportScope(rows,state=" in html
    assert "updateLatestExportScope(rows)" in html
    assert "updateLatestExportScope(filteredRows(),state==='loading'?'loading':detailsLoaded?'ready':'deferred')" in html
    assert "status.classList.toggle('is-ready',state==='ready')" in html
    assert "new Date(batch).toLocaleString(locale[lang],{timeZone:'Asia/Taipei'})" in html
    assert "rows.length.toLocaleString(locale[lang])" in html
    assert "匯出範圍：最新明細尚未載入；下載時會自動載入" in html
    assert "Export scope: latest details not loaded; download will load them automatically" in html
    assert "出力範囲：最新明細は未読み込みです。ダウンロード時に自動で読み込みます" in html
    assert "匯出範圍：正在載入最新明細…" in html
    assert "Export scope: last price check {batch} · {count} rows" in html
    assert "出力範囲：最終料金確認日時 {batch} · {count}件" in html
    assert ".export-scope-status.is-ready" in Path("public/assets/css/header-tools.css").read_text(encoding="utf-8")
    assert "overflow-wrap:anywhere" in html


def test_latest_and_history_link_to_one_trilingual_export_dictionary():
    latest = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")
    dictionary = Path("public/export-schema.html").read_text(encoding="utf-8")
    schema = json.loads(Path("public/export-schema.json").read_text(encoding="utf-8"))

    for html in (latest, history):
        assert "function ensureExportDictionaryLink()" in html
        assert "href='./export-schema.html'" in html
        assert "查看匯出資料字典（schema 1.1）" in html
        assert "View export data dictionary (schema 1.1)" in html
        assert "出力データ辞書を見る（schema 1.1）" in html

    assert "fetch('./export-schema.json')" in dictionary
    assert 'href="./export-schema.json" id="schemaJson" download' in dictionary
    assert "schema.schema_version" in dictionary
    assert "schema.field_groups" in dictionary
    assert "scope-grid" in dictionary
    assert "JSON null and an empty CSV cell" in dictionary
    assert "JSON の null と CSV の空セル" in dictionary
    assert "JSON 的 null 與 CSV 的空白儲存格" in dictionary
    assert "JSONL 是權威來源" in dictionary
    assert "JSONL is authoritative" in dictionary
    assert "JSONL が正本" in dictionary
    assert 'aria-pressed="true"' in dictionary
    assert "overflow-wrap:anywhere" in dictionary

    assert schema["schema_version"] == "1.1"
    assert {scope["key"] for scope in schema["scopes"]} == {
        "latest_filtered_rows",
        "selected_month_hotel_details",
        "selected_year_hotel_details",
        "weekly_digest",
        "warehouse_all_history",
        "filtered_field_dictionary",
        "single_field_definition",
        "single_scope_definition",
    }
    assert "item.description?.[lang]||item.description?.en||''" in dictionary
    assert "schema.scope_semantics.categories[item.category]?.[lang]" in dictionary
    assert "schema.scope_semantics.contains_hotel_rate_rows[String(item.contains_hotel_rate_rows)]?.[lang]" in dictionary
    assert 'class="scope-kind"' in dictionary
    assert "t.scope[item.key]" not in dictionary
    assert "derivedScopeCopy" not in dictionary
    for key in ("filtered_field_dictionary", "single_field_definition", "single_scope_definition"):
        descriptions = next(scope for scope in schema["scopes"] if scope["key"] == key)["description"]
        assert all(descriptions[locale] for locale in ("zh", "en", "ja"))
    assert schema["scope_semantics"]["categories"]["rate_rows"] == {
        "zh": "房價明細列",
        "en": "Hotel-rate rows",
        "ja": "ホテル料金明細行",
    }
    assert schema["scope_semantics"]["contains_hotel_rate_rows"]["false"] == {
        "zh": "不含飯店房價資料列",
        "en": "Does not contain hotel-rate rows",
        "ja": "ホテル料金行を含まない",
    }
    assert "const scopePermalinkCopy={zh:'連結至資料範圍 {scope}'" in dictionary
    assert "en:'Link to data scope {scope}'" in dictionary
    assert "ja:'データ範囲 {scope} へのリンク'" in dictionary
    assert "const scopeLinkCopy={zh:{label:'複製資料範圍 {scope} 連結'" in dictionary
    assert "const scopeDefinitionCopy={zh:{label:'複製資料範圍 {scope} 定義 JSON'" in dictionary
    assert "en:{label:'Copy definition JSON for data scope {scope}'" in dictionary
    assert "ja:{label:'データ範囲 {scope} の定義 JSON をコピー'" in dictionary
    assert "const scopeDefinitionDownload={zh:{label:'下載資料範圍 {scope} 定義 JSON'" in dictionary
    assert "en:{label:'Download definition JSON for data scope {scope}'" in dictionary
    assert "ja:{label:'データ範囲 {scope} の定義 JSON をダウンロード'" in dictionary
    assert "function scopeAnchorId(key)" in dictionary
    assert "/^[a-z0-9_]+$/.test(key)&&schema?.scopes.some(item=>item.key===key)" in dictionary
    assert "function scopeCardHtml(item)" in dictionary
    assert 'class="scope" id="${id}"' in dictionary
    assert 'class="scope-permalink" href="#${id}"' in dictionary
    assert 'data-copy-scope-link="${esc(item.key)}"' in dictionary
    assert 'data-copy-scope-definition="${esc(item.key)}"' in dictionary
    assert 'data-download-scope-definition="${esc(item.key)}"' in dictionary
    assert "function ensureScopeLinkCopyStatus()" in dictionary
    assert "function ensureScopeDefinitionCopyStatus()" in dictionary
    assert "function ensureScopeDefinitionDownloadStatus()" in dictionary
    assert "async function copyScopeLink(key)" in dictionary
    assert "url.hash=id" in dictionary
    assert "navigator.clipboard.writeText(url.href)" in dictionary
    assert "else legacyCopy(url.href)" in dictionary
    assert "function singleScopeDefinition(key)" in dictionary
    assert "scope:{key:'single_scope_definition',registered_scope:key}" in dictionary
    assert "registered_scope:contract" in dictionary
    assert "category_labels:schema.scope_semantics.categories[contract.category]" in dictionary
    assert "contains_hotel_rate_rows_labels:schema.scope_semantics.contains_hotel_rate_rows[String(contract.contains_hotel_rate_rows)]" in dictionary
    assert "async function copyScopeDefinition(key)" in dictionary
    assert "JSON.stringify(payload,null,2)+'\\n'" in dictionary
    assert "function scopeDefinitionFilename(key)" in dictionary
    assert "scopeAnchorId(key)?`hotel-pricing-export-scope-${key}.json`:null" in dictionary
    assert "function downloadScopeDefinition(key)" in dictionary
    assert "const payload=singleScopeDefinition(key),filename=scopeDefinitionFilename(key)" in dictionary
    assert "if(!payload||!filename)return" in dictionary
    assert "URL.createObjectURL(blob)" in dictionary
    assert "link.download=filename" in dictionary
    assert "setTimeout(()=>URL.revokeObjectURL(url),0)" in dictionary
    assert "function focusScopeHash()" in dictionary
    assert "window.location.hash.match(/^#scope-([a-z0-9_]+)$/)" in dictionary
    assert "function focusInitialScopeHash()" in dictionary
    assert "function handleSchemaHashChange()" in dictionary
    assert "if(focusScopeHash()){initialScopeHashHandled=true;return}handleFieldHashChange()" in dictionary
    assert "schema.scopes.map(scopeCardHtml).join('')" in dictionary
    assert "document.querySelector('#scopes').addEventListener('click'" in dictionary
    assert "copyScopeDefinition(definitionButton.dataset.copyScopeDefinition)" in dictionary
    assert "downloadScopeDefinition(downloadButton.dataset.downloadScopeDefinition)" in dictionary
    assert ".scope-definition-download-status{display:none}" in dictionary
    assert "window.addEventListener('hashchange',handleSchemaHashChange)" in dictionary
    assert ".scope:target" in dictionary
    assert "@media print{.scope-actions,.scope-link-copy-status{display:none}}" in dictionary
    fields = {field for group in schema["field_groups"] for field in group["fields"]}
    assert {"strict_parity_eligible", "comparison_key", "display_currency", "source_url"} <= fields
    assert schema["authoritative_source"] == "JSONL"
    assert schema["analytics_mirror"].startswith("Parquet")
    assert "function fieldMeta(field)" in dictionary
    assert "definition.nullable?labels.nullable:labels.required" in dictionary
    assert "definition.unknown_allowed?labels.unknown:null" in dictionary
    assert "function fieldDescription(field)" in dictionary
    assert "description[lang]||description.en||''" in dictionary
    assert "function groupText(group,kind)" in dictionary
    assert "values[lang]||values.en||group?.key||''" in dictionary
    assert "groupText(group,'label')" in dictionary
    assert "groupText(group,'description')" in dictionary
    assert "copy[lang].groups" not in dictionary
    assert 'class="field-description"' in dictionary
    assert "可為空值" in dictionary
    assert "unknown allowed" in dictionary
    assert "履歴 CSV" in dictionary
    assert ".field-card" in dictionary
    assert ".field-description" in dictionary
    assert "const permalinkCopy={zh:'連結至欄位 {field}',en:'Link to field {field}',ja:'項目 {field} へのリンク'}" in dictionary
    assert "const fieldLinkCopy={zh:{label:'複製欄位 {field} 連結'" in dictionary
    assert "en:{label:'Copy link to field {field}'" in dictionary
    assert "ja:{label:'項目 {field} のリンクをコピー'" in dictionary
    assert "const fieldDefinitionCopy={zh:{label:'複製欄位 {field} 定義 JSON'" in dictionary
    assert "en:{label:'Copy definition JSON for field {field}'" in dictionary
    assert "ja:{label:'項目 {field} の定義 JSON をコピー'" in dictionary
    assert "const fieldDefinitionDownload={zh:{label:'下載欄位 {field} 定義 JSON'" in dictionary
    assert "en:{label:'Download definition JSON for field {field}'" in dictionary
    assert "ja:{label:'項目 {field} の定義 JSON をダウンロード'" in dictionary
    assert "const jumpCopy={zh:{label:'跳至欄位',placeholder:'不指定欄位'},en:{label:'Jump to field',placeholder:'No field selected'},ja:{label:'項目へ移動',placeholder:'項目を指定しない'}}" in dictionary
    assert "function fieldAnchorId(field)" in dictionary
    assert "/^[a-z0-9_]+$/.test(field)" in dictionary
    assert "function fieldCardHtml(field)" in dictionary
    assert 'class="field-card" id="${id}"' in dictionary
    assert 'class="field-permalink" href="#${id}" aria-label="${esc(label)}" title="${esc(label)}"' in dictionary
    assert 'data-copy-field-link="${esc(field)}" aria-label="${esc(copyLabel)}" title="${esc(copyLabel)}"' in dictionary
    assert 'data-copy-field-definition="${esc(field)}" aria-label="${esc(definitionLabel)}" title="${esc(definitionLabel)}"' in dictionary
    assert 'data-download-field-definition="${esc(field)}"' in dictionary
    assert "function ensureFieldLinkCopyStatus()" in dictionary
    assert "status.setAttribute('role','status')" in dictionary
    assert "status.setAttribute('aria-live','polite')" in dictionary
    assert "async function copyFieldLink(field)" in dictionary
    assert "if(!id||!schema.field_definitions[field])return" in dictionary
    assert "navigator.clipboard.writeText(url.href)" in dictionary
    assert "else legacyCopy(url.href)" in dictionary
    assert "function singleFieldDefinition(field)" in dictionary
    assert "scope:{key:'single_field_definition',field}" in dictionary
    assert "group_key:group.key" in dictionary
    assert "field_group:{key:group.key,label:group.label,description:group.description}" in dictionary
    assert "csv_positions:csvPositions(field)" in dictionary
    assert "permalink:permalink.href" in dictionary
    assert "async function copyFieldDefinition(field)" in dictionary
    assert "JSON.stringify(payload,null,2)+'\\n'" in dictionary
    assert "else legacyCopy(text)" in dictionary
    assert "function ensureFieldDefinitionDownloadStatus()" in dictionary
    assert "function fieldDefinitionFilename(field)" in dictionary
    assert "fieldAnchorId(field)&&schema.field_definitions[field]?`hotel-pricing-export-field-${field}.json`:null" in dictionary
    assert "function downloadFieldDefinition(field)" in dictionary
    assert "const payload=singleFieldDefinition(field),filename=fieldDefinitionFilename(field)" in dictionary
    assert "if(!payload||!filename)return" in dictionary
    assert "link.download=filename" in dictionary
    assert "setTimeout(()=>URL.revokeObjectURL(url),0)" in dictionary
    assert "document.querySelector('#fields').addEventListener('click'" in dictionary
    assert "downloadFieldDefinition(downloadButton.dataset.downloadFieldDefinition)" in dictionary
    assert "@media print{.field-definition-download,.field-definition-download-status{display:none}}" in dictionary
    assert "function ensureFieldJumpControl()" in dictionary
    assert "event.target.value?jumpToField(event.target.value):clearFieldJump()" in dictionary
    assert "function clearFieldJump()" in dictionary
    assert "url.hash=''" in dictionary
    assert "currentFilteredFields().includes(field)" in dictionary
    assert "history.replaceState(null,'',url)" in dictionary
    assert "card.focus({preventScroll:true})" in dictionary
    assert "card.scrollIntoView({block:'center'})" in dictionary
    assert "select.disabled=!fields.length" in dictionary
    assert "fields.includes(previous)?previous:fields.includes(hashField)?hashField:''" in dictionary
    assert "renderFieldJump(fields);focusInitialFieldHash()" in dictionary
    assert "function focusVisibleFieldHash()" in dictionary
    assert "!currentFilteredFields().includes(match[1])" in dictionary
    assert "if(select)select.value=match[1]" in dictionary
    assert "function handleFieldHashChange()" in dictionary
    assert "if(!window.location.hash)" in dictionary
    assert "window.addEventListener('hashchange',handleSchemaHashChange)" in dictionary
    assert "function focusInitialFieldHash()" in dictionary
    assert "if(focusVisibleFieldHash())initialFieldHashHandled=true" in dictionary
    assert "window.location.hash.match(/^#field-([a-z0-9_]+)$/)" in dictionary
    assert "!schema.field_definitions[match[1]]" in dictionary
    assert "card.focus({preventScroll:true})" in dictionary
    assert "card.scrollIntoView({block:'center'})" in dictionary
    assert ".field-card:target" in dictionary
    assert "@media print{.field-permalink,.field-link-copy,.field-definition-copy,.field-link-copy-status,.field-definition-copy-status{display:none}}" in dictionary
    assert "@media print{.field-jump{display:none}}" in dictionary
    assert "@media(max-width:720px){.field-jump{align-items:stretch;flex-direction:column}" in dictionary
    assert "grid-template-columns:repeat(2,minmax(0,1fr))" in dictionary
    assert "classList.add('field-dictionary-panel')" in dictionary
    assert "@media print{.field-dictionary-panel{break-inside:auto}" in dictionary
    assert ".field-dictionary-panel .field-group{break-inside:auto}" in dictionary
    assert ".field-dictionary-panel .field-card{break-inside:avoid;page-break-inside:avoid}" in dictionary
    assert ".field-dictionary-panel .field-group>h3,.field-dictionary-panel .field-group>p{break-after:avoid;page-break-after:avoid}" in dictionary


def test_machine_readable_schema_matches_ordered_csv_columns_and_field_contracts():
    latest = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")
    schema = json.loads(Path("public/export-schema.json").read_text(encoding="utf-8"))

    def columns_from(html):
        match = re.search(r"const rateExportColumns=(\[[^\]]+\]);", html)
        assert match
        return ast.literal_eval(match.group(1))

    assert schema["csv_columns"]["latest"] == columns_from(latest)
    assert schema["csv_columns"]["history"] == columns_from(history)
    exported_fields = set(schema["csv_columns"]["latest"]) | set(schema["csv_columns"]["history"])
    grouped_fields = {field for group in schema["field_groups"] for field in group["fields"]}
    assert exported_fields <= grouped_fields
    assert grouped_fields == set(schema["field_definitions"])
    for definition in schema["field_definitions"].values():
        assert definition["type"] in {"string", "date", "datetime", "integer", "number", "boolean"}
        assert isinstance(definition["nullable"], bool)
        assert isinstance(definition["unknown_allowed"], bool)


def test_export_dictionary_shows_and_copies_ordered_csv_columns():
    html = Path("public/export-schema.html").read_text(encoding="utf-8")
    schema = json.loads(Path("public/export-schema.json").read_text(encoding="utf-8"))

    assert 'id="columnOrderTitle"' in html
    assert html.count('data-copy-columns=') == 2
    assert 'id="copyStatus" role="status" aria-live="polite"' in html
    assert 'aria-controls="latestColumns" aria-describedby="copyStatus"' in html
    assert 'aria-controls="historyColumns" aria-describedby="copyStatus"' in html
    assert "schema.csv_columns[kind].map" in html
    assert "schema.csv_columns[kind].join(',')" in html
    assert "navigator.clipboard&&window.isSecureContext" in html
    assert "navigator.clipboard.writeText(text)" in html
    assert "function legacyCopy(text)" in html
    assert "document.execCommand('copy')" in html
    assert "CSV 欄位順序" in html
    assert "CSV column order" in html
    assert "CSV 項目順序" in html
    assert "已複製 {kind} 欄名" in html
    assert "Copied {kind} column names" in html
    assert "{kind} の項目名をコピーしました" in html
    assert ".column-order-grid,.column-order{grid-template-columns:1fr}" in html
    assert "@media print{.copy-columns,.copy-status{display:none}" in html
    assert len(schema["csv_columns"]["latest"]) == 38
    assert len(schema["csv_columns"]["history"]) == 46


def test_export_dictionary_filters_fields_by_query_and_output_scope():
    html = Path("public/export-schema.html").read_text(encoding="utf-8")

    assert 'id="fieldSearch" type="search"' in html
    assert 'id="fieldOutput" aria-controls="fields"' in html
    assert '<option value="all"></option>' in html
    assert '<option value="latest"></option>' in html
    assert '<option value="history"></option>' in html
    assert 'id="fieldFilterStatus" role="status" aria-live="polite"' in html
    assert "function renderFields()" in html
    assert "schema.field_groups.map" in html
    assert "function orderedFieldsForOutput(output)" in html
    assert "schema.csv_columns[output]" in html
    assert "[...Object.values(group.label||{}),...Object.values(group.description||{})].join(' ')" in html
    assert "locale.groups[group.key]" not in html
    assert "function normalizeSearchText(value)" in html
    assert ".normalize('NFKC').toLocaleLowerCase().replace(/\\s+/g,' ').trim()" in html
    assert "function currentSearchState()" in html
    assert "tokens:normalized?normalized.split(' '):[]" in html
    assert "const{tokens}=currentSearchState()" in html
    assert "[field,searchableGroupText,...Object.values(definition.description||{})].join(' ')" in html
    assert "tokens.every(token=>searchableText.includes(token))" in html
    assert "schema.field_groups.reduce" in html
    assert "addEventListener('input',()=>{if(!schema)return;clearFilterActionStatus();syncFieldFilterUrl();renderActiveFilters();renderFields()})" in html
    assert "for(const id of['#fieldOutput','#fieldType','#fieldValue','#fieldApplicability'])" in html
    assert "addEventListener('change',()=>{if(!schema)return;clearFilterActionStatus();syncFieldFilterUrl();renderActiveFilters();renderFields()})" in html
    assert "搜尋欄名、說明或群組" in html
    assert "Search field, description, or group" in html
    assert "項目名・説明・グループを検索" in html
    assert "例如 cancellation、僅有總價、來源證據" in html
    assert "For example: cancellation, total price, source evidence" in html
    assert "例：cancellation、総額、出典証拠" in html
    assert "可跨中英日搜尋；全形與半形視為相同，多個搜尋詞須全部符合。" in html
    assert "Search across Chinese, English, and Japanese." in html
    assert "中国語・英語・日本語を横断して検索できます。" in html
    assert "help.id='fieldSearchHelp'" in html
    assert "search.setAttribute('aria-describedby','fieldSearchHelp fieldFilterStatus')" in html
    assert ".field-search-help" in html
    assert "Object.values(definition.description||{})" in html
    assert "沒有符合目前搜尋與輸出範圍的欄位" in html
    assert "No fields match the current search and output scope" in html
    assert "現在の検索条件と出力範囲に一致する項目はありません" in html
    assert ".field-tools{grid-template-columns:1fr}" in html
    assert "@media print{.field-tools,.active-filters,.filter-link-status,.matching-copy-status,.filtered-download-status{display:none}" in html


def test_export_dictionary_explains_card_action_symbols_from_one_trilingual_source():
    html = Path("public/export-schema.html").read_text(encoding="utf-8")

    assert 'id="scopeActionLegend"' in html
    assert 'id="fieldActionLegend"' in html
    assert "const actionLegendCopy={zh:{title:'卡片動作'" in html
    assert "en:{title:'Card actions'" in html
    assert "ja:{title:'カード操作'" in html
    assert "deepLink:'深層連結'" in html
    assert "copyLink:'Copy link'" in html
    assert "copyDefinition:'定義 JSON をコピー'" in html
    assert "downloadDefinition:'下載定義 JSON'" in html
    assert "function actionLegendHtml()" in html
    assert "['#',labels.deepLink]" in html
    assert "['⧉',labels.copyLink]" in html
    assert "['{ }',labels.copyDefinition]" in html
    assert "['⇩',labels.downloadDefinition]" in html
    assert 'ul aria-label="${esc(labels.title)}"' in html
    assert "function renderActionLegends()" in html
    assert "document.querySelector('#scopeActionLegend').innerHTML=html" in html
    assert "document.querySelector('#fieldActionLegend').innerHTML=html" in html
    assert "renderActionLegends();document.querySelector('#scopes')" in html
    assert "@media(max-width:720px){.action-legend ul{display:grid;grid-template-columns:1fr}" in html
    assert "@media print{.action-legend{display:none}}" in html


def test_export_dictionary_filters_by_schema_registered_field_group():
    html = Path("public/export-schema.html").read_text(encoding="utf-8")

    assert "group:'欄位群組',groupAll:'全部群組'" in html
    assert "group:'Field group',groupAll:'All groups'" in html
    assert "group:'項目グループ',groupAll:'すべてのグループ'" in html
    assert "groupCount:'{label} · {count} 欄'" in html
    assert "groupCount:'{label} · {count} fields'" in html
    assert "groupCount:'{label} · {count}項目'" in html
    assert "function ensureFieldGroupControl()" in html
    assert 'id="fieldGroup" aria-controls="fields"' in html
    assert "function fieldGroupContract(key)" in html
    assert "function selectedFieldGroupContract(key)" in html
    assert "field_count:group.fields.length" in html
    assert "function fieldGroupOptionText(group)" in html
    assert "function renderFieldGroupOptions()" in html
    assert "schema.field_groups.map(group=>`<option" in html
    assert "fieldGroupOptionText(group)" in html
    assert "select.value=fieldGroupContract(selected)?selected:'all'" in html
    assert "groupControl.dataset.requested=group" in html
    assert "schema.field_groups.some(item=>item.key===group)?group:'all'" not in html
    assert "selectedGroup=ensureFieldGroupControl().value" in html
    assert "if(selectedGroup!=='all'&&group.key!==selectedGroup)continue" in html
    assert "['group',labels.group,fieldGroupOptionText(contract)]" in html
    assert "group:'#fieldGroup'" in html
    assert "['output',output],['group',group]" in html
    assert "group=ensureFieldGroupControl().value" in html
    assert "selectedGroupContract=selectedFieldGroupContract(group)" in html
    assert "output,group,selected_group_contract:selectedGroupContract,selected_group_result_count:fields.length,type,value,applicability,filtered_field_count:fields.length" in html
    assert "fields:group.fields.filter(field=>fieldSet.has(field))" in html
    assert "#fieldOutput','#fieldGroup','#fieldType" in html
    assert "repeat(5,minmax(120px,1fr))" in html
    assert "@media(max-width:720px){.field-tools{grid-template-columns:1fr}}" in html


def test_export_dictionary_summarizes_selected_field_group_without_conflating_counts():
    html = Path("public/export-schema.html").read_text(encoding="utf-8")

    assert "const selectedGroupSummaryCopy={zh:{title:'所選群組摘要'" in html
    assert "en:{title:'Selected group summary'" in html
    assert "ja:{title:'選択グループの概要'" in html
    assert "allDescription:'目前顯示所有欄位群組。'" in html
    assert "selectedResult:'群組共 {total} 欄 · 其他條件後符合 {matched} 欄'" in html
    assert "allResult:'Matching current filters: {matched}'" in html
    assert "selectedResult:'{total} in group · Matching after other filters: {matched}'" in html
    assert "selectedResult:'グループ全体 {total}項目 · 他の条件適用後 {matched}項目'" in html
    assert "function ensureSelectedGroupSummary()" in html
    assert "container.setAttribute('role','status')" in html
    assert "container.setAttribute('aria-live','polite')" in html
    assert "container.setAttribute('aria-atomic','true')" in html
    assert "container.setAttribute('aria-labelledby','selectedGroupSummaryName')" in html
    assert "container.setAttribute('aria-describedby','selectedGroupSummaryResult selectedGroupSummaryDescription')" in html
    assert "name.id='selectedGroupSummaryName'" in html
    assert "result.id='selectedGroupSummaryResult'" in html
    assert "description.id='selectedGroupSummaryDescription'" in html
    assert "container.append(name,result,description)" in html
    assert "document.querySelector('#activeFilters').after(container)" in html
    assert "function summaryFieldCount(count){return lang==='en'?`${count} ${count===1?'field':'fields'}`:String(count)}" in html
    assert "function renderSelectedGroupSummary(fields=currentFilteredFields())" in html
    assert "contract=selectedFieldGroupContract(ensureFieldGroupControl().value)" in html
    assert "matched=summaryFieldCount(fields.length)" in html
    assert "result.textContent=labels.allResult.replace('{matched}',matched)" in html
    assert "labels.selectedResult.replace('{total}',summaryFieldCount(contract.field_count)).replace('{matched}',matched)" in html
    assert "groupText(contract,'description')" in html
    selected_render = html.split("function renderSelectedGroupSummary", 1)[1].split(
        "function safeFilenameFieldGroup", 1
    )[0]
    assert "container.innerHTML" not in selected_render
    assert "container.setAttribute('aria-label'" not in selected_render
    assert "renderSelectedGroupSummary(fields);renderApplicabilitySummary(fields)" in html
    assert "selected_group_contract:selectedGroupContract,selected_group_result_count:fields.length" in html
    assert ".selected-group-summary{display:grid" in html
    assert "@media(max-width:720px){.selected-group-summary{grid-template-columns:1fr}" in html
    assert "@media print{.selected-group-summary{break-inside:avoid}}" in html


def test_export_dictionary_filter_state_is_shareable_and_resettable():
    html = Path("public/export-schema.html").read_text(encoding="utf-8")

    assert 'id="fieldSearch" type="search" maxlength="120"' in html
    assert 'id="resetFields" type="button"' in html
    assert "const FIELD_QUERY_LIMIT=120" in html
    assert "VALID_FIELD_OUTPUTS=new Set(['all','latest','history'])" in html
    assert "function restoreFieldFilters()" in html
    assert "new URLSearchParams(window.location.search)" in html
    assert "query.length<=FIELD_QUERY_LIMIT?query:''" in html
    assert "VALID_FIELD_OUTPUTS.has(output)?output:'all'" in html
    assert "function syncFieldFilterUrl()" in html
    assert "new URL(window.location.href)" in html
    assert "url.searchParams.set('q',query)" in html
    assert "for(const[name,current]of[['output',output],['group',group],['type',type],['value',value],['applicability',applicability]])" in html
    assert "url.searchParams.set(name,current)" in html
    assert "history.replaceState(null,'',url)" in html
    assert "function resetFieldFilters()" in html
    assert "document.querySelector('#fieldSearch').focus()" in html
    assert "restoreFieldFilters();fetch('./export-schema.json')" in html
    assert "重設篩選" in html
    assert "Reset filters" in html
    assert "絞り込みをリセット" in html
    assert ".reset-fields,.copy-filter-link,.copy-matching-fields,.download-filtered-schema{width:100%}" in html


def test_export_dictionary_copies_current_filtered_link_accessibly():
    html = Path("public/export-schema.html").read_text(encoding="utf-8")

    assert 'id="copyFilterLink" type="button" aria-describedby="filterLinkStatus"' in html
    assert 'id="filterLinkStatus" role="status" aria-live="polite"' in html
    assert "async function copyFieldFilterLink()" in html
    assert "canonicalUrl=syncFieldFilterUrl();try" in html
    assert "navigator.clipboard.writeText(canonicalUrl)" in html
    assert "else legacyCopy(canonicalUrl)" in html
    assert "document.querySelector('#filterLinkStatus').textContent=labels.linkSuccess" in html
    assert "document.querySelector('#filterLinkStatus').textContent=labels.linkFailure" in html
    assert "addEventListener('click',()=>schema&&copyFieldFilterLink())" in html
    assert "document.querySelector('#copyFilterLink').textContent=labels.copyLink" in html
    assert "複製目前篩選連結" in html
    assert "Copy filtered link" in html
    assert "現在の絞り込みリンクをコピー" in html
    assert ".field-actions{display:grid;grid-column:auto;grid-template-columns:1fr}" in html
    assert "@media print{.field-tools,.active-filters,.filter-link-status,.matching-copy-status,.filtered-download-status{display:none}" in html
    assert "function clearFilterActionStatus()" in html
    assert "clearFilterActionStatus();syncFieldFilterUrl()" in html


def test_export_dictionary_previews_the_canonical_filtered_share_link():
    html = Path("public/export-schema.html").read_text(encoding="utf-8")
    preview = html.split("function renderFilterLinkPreview()", 1)[1].split(
        "async function copyFieldFilterLink", 1
    )[0]

    assert "const filterLinkPreviewCopy={zh:{title:'目前分享連結'" in html
    assert "en:{title:'Current share link'" in html
    assert "ja:{title:'現在の共有リンク'" in html
    assert "empty:'未啟用篩選條件，將分享乾淨頁面連結'" in html
    assert "empty:'No filters active; the clean page link will be shared'" in html
    assert "empty:'絞り込み条件なし。クリーンなページリンクを共有します'" in html
    assert "buttonReady:'複製目前篩選連結（{count} 個條件）'" in html
    assert "buttonReady:'Copy filtered link ({count} filters)'" in html
    assert "readyOne:'1 filter active'" in html
    assert "buttonReadyOne:'Copy filtered link (1 filter)'" in html
    assert "buttonReady:'現在の絞り込みリンクをコピー（{count}件）'" in html
    assert "function activeFieldFilterCount()" in html
    assert "Number(Boolean(query))+values.filter(value=>value!=='all').length" in html
    assert "function ensureFilterLinkPreview()" in html
    assert "preview.id='filterLinkPreview'" in html
    assert "preview.className='filter-link-preview'" in html
    assert "preview.setAttribute('role','status')" in html
    assert "preview.setAttribute('aria-live','polite')" in html
    assert "preview.setAttribute('aria-atomic','true')" in html
    assert "preview.setAttribute('aria-labelledby','filterLinkPreviewTitle')" in html
    assert "preview.setAttribute('aria-describedby','filterLinkPreviewState')" in html
    assert "title.id='filterLinkPreviewTitle'" in html
    assert "url.id='filterLinkPreviewUrl'" in html
    assert "url.setAttribute('aria-hidden','true')" in html
    assert "state.id='filterLinkPreviewState'" in html
    assert "preview.append(title,url,state)" in html
    assert "button.setAttribute('aria-describedby','filterLinkPreview filterLinkStatus')" in html
    assert "function renderFilterLinkPreview()" in html
    assert "canonicalUrl=syncFieldFilterUrl()" in preview
    assert "readyTemplate=count===1&&labels.readyOne?labels.readyOne:labels.ready" in preview
    assert "buttonTemplate=count===1&&labels.buttonReadyOne?labels.buttonReadyOne:labels.buttonReady" in preview
    assert "button.setAttribute('aria-label',buttonLabel)" in preview
    assert "button.title=buttonLabel" in preview
    assert "preview.querySelector('#filterLinkPreviewTitle').textContent=labels.title" in preview
    assert "preview.querySelector('#filterLinkPreviewUrl').textContent=canonicalUrl" in preview
    assert "preview.querySelector('#filterLinkPreviewState').textContent=count?readyTemplate.replace('{count}',count):labels.empty" in preview
    assert "preview.innerHTML" not in preview
    assert "preview.setAttribute('aria-label'" not in preview
    assert "renderFilterLinkPreview();renderFilteredFieldActions()" in html
    assert "history.replaceState(null,'',url);return url.href" in html
    assert ".filter-link-preview code{min-width:0;overflow-wrap:anywhere;word-break:break-word}" in html
    assert "@media(max-width:720px){.filter-link-preview{grid-template-columns:1fr}}" in html
    assert "@media print{.filter-link-preview{display:none}}" in html


def test_export_dictionary_copies_matching_fields_in_schema_order():
    html = Path("public/export-schema.html").read_text(encoding="utf-8")

    assert 'id="copyMatchingFields" type="button" aria-describedby="matchingCopyStatus"' in html
    assert 'id="matchingCopyStatus" role="status" aria-live="polite"' in html
    assert "function orderedFieldsForOutput(output)" in html
    assert "[...new Set(output==='all'?[...schema.csv_columns.latest,...schema.csv_columns.history]:schema.csv_columns[output])]" in html
    assert "function currentFilteredFields()" in html
    assert "orderedFieldsForOutput(output).filter(field=>matched.has(field))" in html
    assert "async function copyMatchingFieldNames()" in html
    assert "if(!fields.length){status.textContent=labels.matchingEmpty;return}" in html
    assert "const text=fields.join(',')" in html
    assert "navigator.clipboard.writeText(text)" in html
    assert "else legacyCopy(text)" in html
    assert "labels.matchingSuccess.replace('{count}',fields.length)" in html
    assert "addEventListener('click',()=>schema&&copyMatchingFieldNames())" in html
    assert "複製符合欄名" in html
    assert "Copy matching names" in html
    assert "一致する項目名をコピー" in html
    assert "目前沒有可複製的符合欄名" in html
    assert "No matching field names to copy" in html
    assert "コピーできる一致項目はありません" in html
    assert "@media print{.field-tools,.active-filters,.filter-link-status,.matching-copy-status,.filtered-download-status{display:none}" in html


def test_export_dictionary_downloads_filtered_machine_readable_subset():
    html = Path("public/export-schema.html").read_text(encoding="utf-8")

    assert 'id="downloadFilteredSchema" type="button" aria-describedby="filteredDownloadStatus"' in html
    assert 'id="filteredDownloadStatus" role="status" aria-live="polite"' in html
    assert "function filteredSchemaSubset()" in html
    assert "export_schema_version:schema.schema_version" in html
    assert "key:'filtered_field_dictionary'" in html
    assert "query:search.query" in html
    assert "search_semantics:{normalization:['unicode_nfkc','locale_lowercase','collapse_whitespace']" in html
    assert "token_operator:'AND'" in html
    assert "normalized_tokens:search.tokens" in html
    assert "output,group,selected_group_contract:selectedGroupContract,selected_group_result_count:fields.length,type,value,applicability,filtered_field_count:fields.length" in html
    assert "fields,field_definitions:Object.fromEntries(fields.map" in html
    assert "field_groups:schema.field_groups.map" in html
    assert "label:group.label,description:group.description" in html
    assert "function downloadFilteredSchemaSubset()" in html
    assert "if(!subset.fields.length){status.textContent=labels.downloadEmpty;return}" in html
    assert "new Blob([JSON.stringify(subset,null,2)+'\\n'],{type:'application/json;charset=utf-8'})" in html
    assert "URL.createObjectURL(blob)" in html
    assert "link.download=filteredSchemaFilename(subset.scope)" in html
    assert "setTimeout(()=>URL.revokeObjectURL(url),0)" in html
    assert "labels.downloadSuccess.replace('{count}',subset.fields.length)" in html
    assert "addEventListener('click',()=>schema&&downloadFilteredSchemaSubset())" in html
    assert "下載篩選欄位 JSON" in html
    assert "Download filtered fields JSON" in html
    assert "絞り込み項目 JSON をダウンロード" in html
    assert "目前沒有可下載的篩選欄位" in html
    assert "No filtered fields to download" in html
    assert "ダウンロードできる絞り込み項目はありません" in html


def test_filtered_schema_subset_is_self_describing_and_uses_safe_filename_parts():
    html = Path("public/export-schema.html").read_text(encoding="utf-8")

    assert "schema_reference:{version:schema.schema_version,url:new URL('./export-schema.json',window.location.href).href}" in html
    assert "csv_position_semantics:{base:1,missing:null" in html
    assert "One-based CSV column positions; null means the field is not present in that CSV output." in html
    assert "function safeFilenameFieldGroup(value)" in html
    assert "value==='all'?'all'" in html
    assert "/^[a-z0-9_]+$/.test(value)&&fieldGroupContract(value)?value:'all'" in html
    assert "function filteredSchemaFilename(scope)" in html
    assert "VALID_FIELD_OUTPUTS.has(scope.output)?scope.output:'all'" in html
    assert "group=safeFilenameFieldGroup(scope.group)" in html
    assert "VALID_FIELD_TYPES.has(scope.type)?scope.type:'all'" in html
    assert "VALID_FIELD_VALUES.has(scope.value)?scope.value:'all'" in html
    assert "VALID_FIELD_APPLICABILITY.has(scope.applicability)?scope.applicability:'all'" in html
    assert "Number.isInteger(scope.filtered_field_count)&&scope.filtered_field_count>=0" in html
    assert "hotel-pricing-export-fields-${output}-${group}-${type}-${value}-${applicability}-${count}.json" in html
    assert "hotel-pricing-export-fields-${output}-${type}-${value}-${applicability}-${count}.json" not in html
    assert "scope.query" not in html.split("function filteredSchemaFilename(scope)", 1)[1].split("function downloadFilteredSchemaSubset", 1)[0]


def test_export_dictionary_previews_current_filtered_download_filename():
    html = Path("public/export-schema.html").read_text(encoding="utf-8")
    field_actions = html.split("function renderFilteredFieldActions()", 1)[1].split(
        "function downloadFilteredSchemaSubset", 1
    )[0]

    assert "const filteredDownloadPreviewCopy={zh:{title:'目前下載檔名'" in html
    assert "en:{title:'Current download filename'" in html
    assert "ja:{title:'現在のダウンロードファイル名'" in html
    assert "empty:'目前 0 欄，不會產生檔案'" in html
    assert "empty:'0 fields match; no file will be created'" in html
    assert "empty:'一致項目は 0 件のため、ファイルは作成されません'" in html
    assert "buttonReady:'下載 {count} 欄：{filename}'" in html
    assert "buttonReady:'Download {count} fields: {filename}'" in html
    assert "buttonReady:'{count}項目をダウンロード：{filename}'" in html
    assert "buttonEmpty:'沒有符合欄位，無法下載'" in html
    assert "buttonEmpty:'No matching fields; download unavailable'" in html
    assert "buttonEmpty:'一致項目がないためダウンロードできません'" in html
    assert "copyReady:'複製 {count} 個符合欄名'" in html
    assert "copyReady:'Copy {count} matching field names'" in html
    assert "copyReady:'一致する項目名を {count} 件コピー'" in html
    assert "copyEmpty:'沒有符合欄位，無法複製'" in html
    assert "copyEmpty:'No matching fields; copy unavailable'" in html
    assert "copyEmpty:'一致項目がないためコピーできません'" in html
    assert "function ensureFilteredDownloadPreview()" in html
    assert "preview.id='filteredDownloadPreview'" in html
    assert "preview.className='filtered-download-preview'" in html
    assert "preview.setAttribute('role','status')" in html
    assert "preview.setAttribute('aria-live','polite')" in html
    assert "preview.setAttribute('aria-atomic','true')" in html
    assert "preview.setAttribute('aria-labelledby','filteredDownloadPreviewTitle')" in html
    assert "preview.setAttribute('aria-describedby','filteredDownloadPreviewState')" in html
    assert "title.id='filteredDownloadPreviewTitle'" in html
    assert "filename.id='filteredDownloadPreviewFilename'" in html
    assert "state.id='filteredDownloadPreviewState'" in html
    assert "preview.append(title,filename,state)" in html
    assert "button.setAttribute('aria-describedby','filteredDownloadPreview filteredDownloadStatus')" in html
    assert "button.after(preview)" in html
    assert "function renderFilteredFieldActions()" in html
    assert "subset=filteredSchemaSubset()" in html
    assert "currentFilteredFields()" not in field_actions
    assert "title=preview.querySelector('#filteredDownloadPreviewTitle')" in html
    assert "filenameNode=preview.querySelector('#filteredDownloadPreviewFilename')" in html
    assert "state=preview.querySelector('#filteredDownloadPreviewState')" in html
    assert "title.textContent=labels.title" in html
    assert "if(!subset.fields.length){filenameNode.textContent='';filenameNode.hidden=true;state.textContent=labels.empty" in html
    assert "downloadButton.setAttribute('aria-label',labels.buttonEmpty)" in html
    assert "downloadButton.title=labels.buttonEmpty" in html
    assert "copyButton.disabled=true" in html
    assert "copyButton.setAttribute('aria-label',labels.copyEmpty)" in html
    assert "copyButton.title=labels.copyEmpty" in html
    assert "const filename=filteredSchemaFilename(subset.scope)" in html
    assert "downloadLabel=labels.buttonReady.replace('{count}',subset.fields.length).replace('{filename}',filename)" in html
    assert "copyLabel=labels.copyReady.replace('{count}',subset.fields.length)" in html
    assert "filenameNode.hidden=false" in html
    assert "filenameNode.textContent=filename" in html
    assert "state.textContent=labels.ready.replace('{count}',subset.fields.length)" in html
    assert "downloadButton.disabled=false" in html
    assert "downloadButton.setAttribute('aria-label',downloadLabel)" in html
    assert "downloadButton.title=downloadLabel" in html
    assert "copyButton.disabled=false" in html
    assert "copyButton.setAttribute('aria-label',copyLabel)" in html
    assert "copyButton.title=copyLabel" in html
    assert "preview.innerHTML" not in field_actions
    assert "preview.setAttribute('aria-label'" not in field_actions
    assert "renderFilteredFieldActions();renderFieldJump(fields)" in html
    assert ".filtered-download-preview code{min-width:0;overflow-wrap:anywhere}" in html
    assert ".copy-matching-fields:disabled" in html
    assert ".download-filtered-schema:disabled" in html
    assert "cursor:not-allowed;opacity:.6" in html
    assert "@media(max-width:720px){.filtered-download-preview{grid-template-columns:1fr}}" in html
    assert "@media print{.filtered-download-preview{display:none}}" in html


def test_export_dictionary_filters_by_type_and_value_semantics_with_safe_urls():
    html = Path("public/export-schema.html").read_text(encoding="utf-8")

    assert 'id="fieldType" aria-controls="fields"' in html
    assert 'id="fieldValue" aria-controls="fields"' in html
    for field_type in ("string", "date", "datetime", "integer", "number", "boolean"):
        assert f'<option value="{field_type}"></option>' in html
    for value_mode in ("required", "nullable", "unknown"):
        assert f'<option value="{value_mode}"></option>' in html
    assert "VALID_FIELD_TYPES=new Set(['all','string','date','datetime','integer','number','boolean'])" in html
    assert "VALID_FIELD_VALUES=new Set(['all','required','nullable','unknown'])" in html
    assert "typeMatch=type==='all'||definition.type===type" in html
    assert "value==='required'&&!definition.nullable" in html
    assert "value==='nullable'&&definition.nullable" in html
    assert "value==='unknown'&&definition.unknown_allowed" in html
    assert "VALID_FIELD_TYPES.has(type)?type:'all'" in html
    assert "VALID_FIELD_VALUES.has(value)?value:'all'" in html
    assert "for(const id of['#fieldOutput','#fieldType','#fieldValue','#fieldApplicability'])" in html
    assert "for(const id of['#fieldOutput','#fieldGroup','#fieldType','#fieldValue','#fieldApplicability'])document.querySelector(id).value='all'" in html
    assert "基本型別" in html
    assert "Base type" in html
    assert "基本型" in html
    assert "值語意" in html
    assert "Value semantics" in html
    assert "値の意味" in html
    assert "grid-template-columns:minmax(0,2fr) repeat(4,minmax(120px,1fr))" in html


def test_export_dictionary_shows_and_clears_individual_active_filters():
    html = Path("public/export-schema.html").read_text(encoding="utf-8")
    active_render = html.split("function renderActiveFilters()", 1)[1].split(
        "function ensureSelectedGroupSummary", 1
    )[0]

    assert 'class="active-filters" id="activeFilters"' in html
    assert "function renderActiveFilters()" in html
    assert "const activeFilterCopy=" in html
    assert "if(query)filters.push(['q',labels.q,query])" in html
    assert "if(output!=='all')filters.push(['output',labels.output,filterLabels[output]])" in html
    assert "if(type!=='all')filters.push(['type',labels.type,advanced[type]])" in html
    assert "if(value!=='all')filters.push(['value',labels.value,advanced[value]])" in html
    assert "button.className='active-filter-chip'" in html
    assert "button.type='button'" in html
    assert "button.dataset.clearFilter=key" in html
    assert "button.setAttribute('aria-label',labels.remove.replace" in html
    assert "labels.remove.replace('{label}',label).replace('{value}',current)" in html
    assert "button.textContent=`${label}: ${current} ×`" in html
    assert "all.className='active-filter-all'" in html
    assert "all.textContent=labels.all" in html
    assert "container.replaceChildren(...nodes)" in html
    assert "container.innerHTML" not in active_render
    assert "title.textContent=labels.title" in html
    assert "function clearActiveFilter(name)" in html
    assert "const controls={q:'#fieldSearch',output:'#fieldOutput',group:'#fieldGroup',type:'#fieldType',value:'#fieldValue',applicability:'#fieldApplicability'}" in html
    assert "selector=controls[name];if(!selector)return" in html
    assert "const control=document.querySelector(selector);if(!control)return" in html
    assert "control.value=name==='q'?'':'all'" in html
    assert "clearFilterActionStatus();syncFieldFilterUrl();renderActiveFilters();renderFields();control.focus()" in html
    assert "event.target.closest('[data-clear-filter]')" in html
    assert "clearActiveFilter(button.dataset.clearFilter)" in html
    assert "目前條件" in html
    assert "Current filters" in html
    assert "現在の条件" in html
    assert "全部欄位" in html
    assert "All fields" in html
    assert "すべての項目" in html
    assert ".active-filters{align-items:stretch;flex-direction:column}" in html
    assert "@media print{.field-tools,.active-filters" in html


def test_export_dictionary_summarizes_filtered_output_applicability():
    html = Path("public/export-schema.html").read_text(encoding="utf-8")
    applicability_render = html.split("function renderApplicabilitySummary", 1)[1].split(
        "function renderActiveFilters", 1
    )[0]

    assert 'class="applicability-summary" id="applicabilitySummary" role="status" aria-live="polite"' in html
    assert "const applicabilityCopy=" in html
    assert "function fieldApplicabilitySummary(fields=currentFilteredFields())" in html
    assert "counts={latest_only:0,history_only:0,both:0}" in html
    assert "const applicability=fieldApplicability(field)" in html
    assert "if(applicability)counts[applicability]+=1" in html
    assert "function ensureApplicabilitySummary()" in html
    assert "container.setAttribute('aria-atomic','true')" in html
    assert "container.setAttribute('aria-labelledby','applicabilitySummaryTitle')" in html
    assert "container.setAttribute('aria-describedby','applicabilityLatestOnly applicabilityHistoryOnly applicabilityBoth')" in html
    assert "title.id='applicabilitySummaryTitle'" in html
    assert "item.dataset.applicability=key" in html
    assert "label.dataset.applicabilityLabel=key" in html
    assert "count.dataset.applicabilityCount=key" in html
    assert "function renderApplicabilitySummary(fields=currentFilteredFields())" in html
    assert "container.querySelector('#applicabilitySummaryTitle').textContent=labels.title" in html
    assert "container.querySelector(`[data-applicability-label=\"${key}\"]`).textContent=label" in html
    assert "container.querySelector(`[data-applicability-count=\"${key}\"]`).textContent=counts[key]" in html
    assert "container.innerHTML" not in applicability_render
    assert "container.setAttribute('aria-label'" not in applicability_render
    assert "renderApplicabilitySummary(fields)" in html
    assert "output_applicability:fieldApplicabilitySummary(fields)" in html
    assert "符合欄位的輸出適用性" in html
    assert "Output applicability of matching fields" in html
    assert "一致項目の出力適用範囲" in html
    assert "grid-template-columns:repeat(3,minmax(0,1fr))" in html
    assert ".applicability-summary{grid-template-columns:1fr}" in html


def test_export_dictionary_filters_by_shareable_output_applicability():
    html = Path("public/export-schema.html").read_text(encoding="utf-8")

    assert 'id="fieldApplicability" aria-controls="fields"' in html
    for applicability in ("latest_only", "history_only", "both"):
        assert f'<option value="{applicability}"></option>' in html
    assert "VALID_FIELD_APPLICABILITY=new Set(['all','latest_only','history_only','both'])" in html
    assert "function fieldApplicability(field)" in html
    assert "fieldApplicability(field)===applicability" in html
    assert "if(applicability!=='all')filters.push(['applicability',labels.applicability,advanced[applicability]])" in html
    assert "applicability:'#fieldApplicability'" in html
    assert "['applicability',applicability]" in html
    assert "VALID_FIELD_APPLICABILITY.has(applicability)?applicability:'all'" in html
    assert "applicability,filtered_field_count:fields.length" in html
    assert "q/output/group/type/value/applicability" in html
    assert "輸出適用性" in html
    assert "Output applicability" in html
    assert "出力適用範囲" in html
    assert "全部適用性" in html
    assert "All applicability" in html
    assert "すべての適用範囲" in html


def test_export_dictionary_shows_csv_positions_and_exports_them_in_subsets():
    html = Path("public/export-schema.html").read_text(encoding="utf-8")
    schema = json.loads(Path("public/export-schema.json").read_text(encoding="utf-8"))

    assert "function csvPositions(field)" in html
    assert "schema.csv_columns.latest.indexOf(field)" in html
    assert "schema.csv_columns.history.indexOf(field)" in html
    assert "latest:latestIndex<0?null:latestIndex+1" in html
    assert "history:historyIndex<0?null:historyIndex+1" in html
    assert "labels.latest.replace('{position}',positions.latest)" in html
    assert "labels.history.replace('{position}',positions.history)" in html
    assert "csv_positions:Object.fromEntries(fields.map(field=>[field,csvPositions(field)]))" in html
    assert "最新 CSV #{position}" in html
    assert "Latest CSV #{position}" in html
    assert "履歴 CSV #{position}" in html
    assert schema["csv_columns"]["latest"][0] == "hotel_name_display"
    assert schema["csv_columns"]["latest"][-1] == "source_url"
    assert schema["csv_columns"]["history"][0] == "queried_at"
    assert schema["csv_columns"]["history"][-1] == "source_url"


def test_latest_and_history_json_exports_reference_machine_readable_schema():
    latest = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")

    assert "function latestSchemaReference()" in latest
    assert "schema_reference:latestSchemaReference()" in latest
    assert "scopes:['latest_filtered_rows']" in latest
    assert "function historySchemaReference()" in history
    assert "schema_reference:historySchemaReference()" in history
    assert "scopes:[yearSelected()?'selected_year_hotel_details':'selected_month_hotel_details','weekly_digest','warehouse_all_history']" in history
    for html in (latest, history):
        assert "new URL('./export-schema.json',window.location.href).href" in html
        assert "version:'1.1'" in html


def test_history_shows_preaggregated_weekly_executive_digest():
    html = Path("public/history.html").read_text(encoding="utf-8")

    assert 'id="weeklyDigest"' in html
    assert 'data-i18n="weeklyTitle">本週市場摘要' in html
    assert "function renderWeeklyDigest()" in html
    assert "historySummary?.weekly_digest" in html
    assert "hotel_equal_weight_median" not in html
    assert "weekly_digest:historySummary?.weekly_digest||null" in html
    assert "較前 7 日" in html
    assert "週間マーケット概要" in html


def test_home_marks_skipped_candidates_as_alternative_source_collection():
    html = Path("public/index.html").read_text(encoding="utf-8")

    assert "automation_status==='skipped'" in html
    assert "替代來源蒐集中" in html
    assert "暫不支援" not in html
    assert "status-skipped" in html


def test_dashboard_uses_flexible_competitor_room_size_bands():
    home = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")

    metrics = Path("public/assets/js/metrics.js").read_text(encoding="utf-8")
    for html in (home, history):
        assert 'value="45–59㎡" data-i18n="sizeCore"' in html
        assert "45–59㎡（核心比較）" in html
        assert "roomSizeBand" in html
        assert "50–69㎡" not in html
    assert "if (size === null || size <= 0) return 'unknown'" in metrics


def test_both_dashboards_support_dependent_taipei_district_filtering():
    home = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")

    for html in (home, history):
        assert 'id="district" disabled' in html
        assert "cv==='Taipei'" in html
        assert "r.district===district" in html
        assert "allDistricts:'所有行政區'" in html
        assert "district:document.querySelector('#district').value" in html

    assert history.count("if(district)rows=rows.filter(r=>r.district===district)") == 1


def test_city_and_district_limit_the_hotel_selector_options():
    home = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")

    assert "const optionRows=rows.filter(r=>(!cv||r.city===cv)&&(!d.value||r.district===d.value))" in home
    assert "const optionRows=optionBase.filter(r=>(!cv||r.city===cv)&&(!district.value||r.district===district.value))" in history
    for html in (home, history):
        assert "hotels.some(([id])=>id===hv)?hv:''" in html
    assert "document.querySelector('#district').addEventListener('change',()=>{setOptions(" in home
    assert "document.querySelector('#district').addEventListener('change',resetHistoryDetails)" in history


def test_city_and_taipei_district_options_use_geographic_order_and_counts():
    home = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")

    for html in (home, history):
        assert "const CITY_ORDER=['Taipei','New Taipei','NewTaipei','Hsinchu','Taichung'" in html
        assert "DISTRICT_ORDER=['Beitou','Shilin','Zhongshan','Songshan'" in html
        assert "districtHotelIds.get(" in html
        assert "taipeiHotelCount" in html
        assert "geoRank(a,CITY_ORDER)-geoRank(b,CITY_ORDER)" in html
        assert "geoRank(a,DISTRICT_ORDER)-geoRank(b,DISTRICT_ORDER)" in html


def test_both_dashboards_share_a_persistent_competitor_hotel_set():
    home = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")

    for html in (home, history):
        assert 'id="competitorSet"' in html
        assert 'id="competitorGrid"' in html
        assert "localStorage.getItem('hotel-comp-set')" in html
        assert "localStorage.setItem('hotel-comp-set'" in html
        assert "function selectAllCompHotels()" in html
        assert "function clearCompHotels()" in html
        assert "competitor_hotels:activeCompHotelIds()" in html
        assert "競合ホテルセット" in html

    assert "if(compSetConfigured)rows=rows.filter(r=>compSetIds.has(r.hotel_id))" in home
    assert "if(compSetConfigured&&!hotel)rows=rows.filter(r=>compSetIds.has(r.hotel_id))" in history


def test_both_dashboards_repair_empty_or_stale_competitor_sets_on_load():
    home = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")

    for html in (home, history):
        assert "function repairCompSet(rows)" in html
        assert "localStorage.removeItem('hotel-comp-set')" in html
        assert "some(id=>liveIds.has(id))" in html

    assert "repairCompSet(latestRows)" in home
    assert "repairCompSet(summaryRowsCache)" in history
    assert "repairCompSet(allRows)" not in history


def test_ota_controls_stay_hidden_until_real_ota_rates_exist():
    home = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")

    for html in (home, history):
        assert 'id="rateSourceFilter"' in html
        assert "const hasOtaData=rows=>rows.some(r=>sourceOf(r)!=='official')" in html
        assert "function updateOtaVisibility(rows)" in html
        assert "document.querySelector('#rateSourceFilter').hidden=!visible" in html
        assert "localStorage.removeItem('hotel-rate-source')" in html
        assert "const officialSourceNote=" in html
        assert "document.querySelector('.source-note').textContent=officialSourceNote[lang]" in html

    assert 'id="otaComparisonSection"' in home
    assert "document.querySelector('#otaComparisonSection').hidden=!visible" in home
    assert "latestOtaQuotesBySource(latestRows)" in home
    assert "collectionByHotel.get(h.id)?.last_success_at" in home
    assert "OTA 最近查價（台北時間）" in home


def test_home_chart_identifies_hotels_when_hovering_lines_and_points():
    html = Path("public/index.html").read_text(encoding="utf-8")
    chart = Path("public/assets/js/charts.js").read_text(encoding="utf-8")

    assert "renderLineChart({root:'#chart'" in html
    assert 'class="chart-series-hit"' in chart
    assert 'data-tooltip="${escapeHtml(item.name)}"' in chart
    assert "element.addEventListener('pointerenter', show)" in chart
    assert ".chart-series:hover .chart-series-line" in html
    assert "hover a line to identify the hotel" in html


def test_history_charts_identify_hotels_and_rates_on_hover():
    html = Path("public/history.html").read_text(encoding="utf-8")
    chart = Path("public/assets/js/charts.js").read_text(encoding="utf-8")

    assert "function interactiveLineChart(" not in html
    assert "function lineChart(" not in html
    assert 'class="chart-series-hit"' in chart
    assert 'class="chart-tooltip"' in chart
    assert "rootElement.querySelectorAll('[data-tooltip]')" in chart
    assert ".chart-series:hover .chart-series-line" in html
    assert "hover a line to identify the hotel and rate" in html
    assert "renderLineChart({root:'#dailyChart'" in html
    assert "renderLineChart({root:'#curveChart'" in html


def test_home_explains_suite_skew_and_compares_room_types_and_sizes():
    html = Path("public/index.html").read_text(encoding="utf-8")

    assert 'id="coreRoom"' in html
    assert 'data-sort="core"' in html
    assert 'id="priceExplanation"' in html
    assert "function renderPriceExplanation(rows)" in html
    assert "selectedHotel==='capella_taipei'" in html
    assert "106㎡與270㎡套房會明顯拉高整體平均" in html
    assert 'id="roomCatalog"' in html
    assert "function renderRoomCatalog(rows)" in html
    assert "Math.min(...item.values)" in html
    assert "median(item.values)" in html
    assert "Math.max(...item.values)" in html
    assert "filteredRows({ignoreSize:true})" in html
    assert "房型名稱／面積規格" in html
    assert "roomNames=new Set(rows.map" in html
    assert "areaSpecs:new Set(sizes).size" in html
    assert "${h.rooms}</strong><small>／${h.areaSpecs}" in html


def test_history_explains_suite_skew_and_has_room_type_quality_table():
    html = Path("public/history.html").read_text(encoding="utf-8")

    assert 'id="coreRoom"' in html
    assert 'id="priceExplanation"' in html
    assert "function renderHistoryPriceExplanation(rows)" in html
    assert "function renderHistoryRoomCatalog(rows)" in html
    assert 'id="roomCatalog"' in html
    assert "filteredHistoryRows({ignoreSize:true})" in html
    assert "item.size>=80" in html
    assert "invalidUnitPrice" in html
    assert "106㎡與270㎡套房會明顯拉高歷史平均" in html


def test_hotel_profile_page_lists_all_hotels_and_verified_official_profiles():
    html = Path("public/hotels.html").read_text(encoding="utf-8")
    profiles = json.loads(Path("public/data/hotel_profiles.json").read_text(encoding="utf-8"))
    names = json.loads(Path("public/data/hotel_names_zh.json").read_text(encoding="utf-8"))

    assert '<span class="active"><b class="nav-index">03</b>' in html
    assert "catalog=[...(hotelsData.hotels||[]),...(upcomingData.hotels||[])]" in html
    assert "function roomRows(id)" in html
    assert "function renderDetail()" in html
    assert "function facilityValue(profile,key)" in html
    assert "T[lang].unknown" in html
    assert 'id="comparison"' in html
    assert 'id="detail"' in html
    assert "hotel_profiles.json" in html
    assert "hotel_names_zh.json" in html
    assert "function stayTimeItems(profile)" in html
    assert "staySection.id='stayTimes'" in html
    assert "T[lang].stayTimes" in html
    assert len(names["names"]) >= 65

    by_id = {profile["hotel_id"]: profile for profile in profiles["profiles"]}
    assert by_id["regent_taipei"]["stay_times"]["check_in"] == "15:00"
    assert by_id["regent_taipei"]["stay_times"]["check_out"] == "11:00"
    mayfull_stay = by_id["grand_mayfull_taipei"]["stay_times"]
    assert (mayfull_stay["check_in"], mayfull_stay["check_out"]) == ("16:00", "11:00")
    assert mayfull_stay["source_type"] == "official"
    assert mayfull_stay["source_url"] == "https://www.grandmayfull.com/public/room"
    assert all(mayfull_stay["notes"][lang] for lang in ("zh", "en", "ja"))
    assert by_id["royal_nikko_taipei"]["stay_times"] == {
        "check_in": "15:00",
        "check_out": "11:00",
        "source_type": "official",
        "source_url": "https://www.ohm.okura-nikko.com/en/sales_manual/worldwide/pageindices/index22.html",
        "observed_at": "2026-11-30",
    }
    assert set(by_id) >= {"capella_taipei", "intercontinental_taipei", "mo_taipei", "grand_hilai_taipei", "okura_prestige_taipei", "shangrila_taipei", "grand_mayfull_taipei", "grand_hyatt_taipei", "w_taipei", "regent_taipei", "hotel_metropolitan_premier_taipei", "eslite_hotel", "solaria_nishitetsu_taipei", "taipei_marriott", "palais_de_chine", "the_gaia_taipei", "grand_hotel_taipei", "hotel_gracery_taipei", "royal_nikko_taipei", "le_meridien_taipei", "hoshinoya_guguan", "intercontinental_taichung", "windsor_taichung", "grand_hilai_kaohsiung", "intercontinental_kaohsiung", "kaohsiung_marriott", "hotel_nikko_kaohsiung", "silks_club_kaohsiung", "tai_urban_resort", "sheraton_hsinchu", "radium_kagaya_taipei", "grand_view_resort_beitou", "kimpton_da_an", "humble_house_taipei", "indigo_taipei_north", "sheraton_grand_taipei", "courtyard_taipei", "hotel_resonance_taipei", "renaissance_taipei_shihlin", "hotel_proverbs_taipei", "mitsui_garden_taipei_zhongxiao", "doubletree_taipei_zhongshan", "courtyard_taipei_downtown", "the_landis_taipei", "taipei_garden_hotel", "miramar_garden_taipei", "howard_plaza_taipei", "le_meridien_taichung", "millennium_taichung", "the_lin_taichung"}
    assert by_id["episode_hsinchu"]["stay_times"] == {
        "check_in": "15:00",
        "check_out": "11:00",
        "source_type": "official",
        "source_url": "https://www.hyatt.com/jdv-by-hyatt/en-US/hsujd-episode-hsinchu/policies",
    }
    ic_taipei = by_id["intercontinental_taipei"]
    assert ic_taipei["facilities_evidence"]["pool"]["source_url"].endswith("/tpepi/hoteldetail/amenities")
    assert "入住當日 12:00 至退房時免費停車" in ic_taipei["facility_notes"]["zh"]
    assert "Subject to space availability" in ic_taipei["facility_notes"]["en"]
    assert "車いす" in ic_taipei["facility_notes"]["ja"]
    assert ic_taipei["room_inventory"] == 347
    inventory = ic_taipei["room_snapshot"]["inventory_by_category"]
    assert inventory["source_type"] == "dated_media"
    assert inventory["published_at"] == "2026-10-08"
    assert inventory["source_url"] == "https://www.gq.com.tw/article/intercontinental-taipei"
    assert inventory["source_url"] in ic_taipei["source_urls"]
    assert [(item["name_en"], item["room_count"]) for item in inventory["categories"]] == [
        ("Residential-style Suites", 50),
    ]
    assert all("room_count" not in item for item in ic_taipei["room_snapshot"]["rooms"])
    assert ic_taipei["facilities"]["sauna"] is True
    sauna = ic_taipei["facilities_evidence"]["sauna"]
    assert sauna["source_type"] == "dated_media"
    assert sauna["source_url"] in ic_taipei["source_urls"]
    assert ic_taipei["facilities"]["steam_room"] is True
    steam = ic_taipei["facilities_evidence"]["steam_room"]
    assert steam["source_type"] == "dated_media"
    assert steam["published_at"] == "2026-10-08"
    assert steam["source_url"] in ic_taipei["source_urls"]
    assert {key: value for key, value in ic_taipei["stay_times"].items() if key != "notes"} == {
        "check_in": "15:00",
        "check_out": "12:00",
        "source_type": "official",
        "source_url": "https://www.ihg.com/intercontinental/hotels/us/en/taipei/tpepi/hoteldetail",
        "observed_at": "2026-12-02",
    }
    assert "early check-in or late checkout" in ic_taipei["stay_times"]["notes"]["en"]
    for hotel_id in ("intercontinental_taipei", "w_taipei", "taipei_marriott"):
        profile = by_id[hotel_id]
        stay_times = profile["stay_times"]
        assert stay_times["source_url"] in profile["source_urls"]
        assert stay_times["source_type"] == "official"
        assert all("18" in stay_times["notes"][language] for language in ("zh", "en", "ja"))
    assert "one complimentary parking space" in by_id["w_taipei"]["stay_times"]["notes"]["en"]
    w_stay = by_id["w_taipei"]["stay_times"]
    assert w_stay["observed_at"] == "2026-12-03"
    assert "無障礙停車位" in w_stay["notes"]["zh"]
    assert "roll-in showers" in w_stay["notes"]["en"]
    assert "車いすで入れるシャワー" in w_stay["notes"]["ja"]
    assert "January 5–17, 2027" in by_id["taipei_marriott"]["facility_notes"]["en"]
    assert len(ic_taipei["restaurants"]) == 7
    dining = {venue["name"]: venue for venue in ic_taipei["restaurants"]}
    assert "breakfast and lunch buffets" in dining["逸匯 Yi Social"]["type_en"]
    for name in ("NTD Eatery", "Akira Back", "DOSA", "Rough Cuts", "逸匯 Yi Social"):
        venue = dining[name]
        assert venue["source_type"] == "official"
        assert venue["source_url"] in ic_taipei["source_urls"]
        assert all(venue[f"type_{lang}"] for lang in ("zh", "en", "ja"))
    assert "06:30–10:00" in dining["逸匯 Yi Social"]["type_zh"]
    assert "closed Tuesdays" in dining["Akira Back"]["type_en"]
    assert "cocktails" in dining["初卉 Thea Lounge"]["type_en"]
    assert "https://www.ihg.com/intercontinental/hotels/tw/zh/taipei/tpepi/hoteldetail/dining" in ic_taipei["source_urls"]
    assert "minimum check-in age of 18" in ic_taipei["facility_notes"]["en"]
    assert ic_taipei["facilities"]["pool"] is True
    assert ic_taipei["facilities"]["fitness"] is True
    assert ic_taipei["lounge"]["available"] is True
    assert ic_taipei["lounge"]["source_type"] == "official"
    assert ic_taipei["lounge"]["access_source_type"] == "official"
    assert ic_taipei["lounge"]["access_source_url"] in ic_taipei["source_urls"]
    assert ic_taipei["lounge"]["access_source_url"] == "https://ictaipei.com/club/"
    policy = ic_taipei["lounge"]["guest_policy"]
    assert policy["source_type"] == "official"
    assert policy["source_url"] == "https://ictaipei.com/faq/"
    assert policy["source_url"] in ic_taipei["source_urls"]
    assert policy["included_companions_per_eligible_guest"] == 1
    assert policy["additional_guest_total_twd"] == {
        "breakfast": 1154, "afternoon_tea": 795, "cocktails": 1372, "full_day": 2888,
    }
    for lang in ("zh", "en", "ja"):
        access = ic_taipei["lounge"][f"access_{lang}"]
        assert all(t in access for t in ("06:30–22:30", "06:30–10:30", "14:30–16:30", "17:30–19:30"))
        assert all(f"NT${price:,}" in access for price in policy["additional_guest_total_twd"].values())
    assert ic_taipei["facilities_evidence"]["fitness"] == {
        "source_type": "official",
        "source_url": "https://www.ihg.com/intercontinental/hotels/tw/zh/taipei/tpepi/hoteldetail/amenities",
        "observed_at": "2026-12-13",
    }
    assert ic_taipei["lounge"]["source_url"] in ic_taipei["source_urls"]
    assert "18th-floor" in ic_taipei["lounge"]["access_en"]
    assert ic_taipei["facilities_evidence"]["pool"]["source_type"] == "official"
    assert ic_taipei["facilities_evidence"]["pool"]["source_url"] in ic_taipei["source_urls"]
    assert all("22:00" in note for note in ic_taipei["facility_notes"].values())
    assert ic_taipei["room_snapshot"]["rooms"][0]["size_sqm"] == 38
    assert "hotel_royal_hsinchu" in by_id
    assert "eda_royal" in by_id
    mitsui = by_id["mitsui_garden_taipei_zhongxiao"]
    assert mitsui["verified_at"] == "2026-11-19"
    assert mitsui["room_inventory"] == 297
    assert mitsui["stay_times"]["source_type"] == "official"
    assert mitsui["stay_times"]["check_in"] == "15:00"
    assert mitsui["stay_times"]["check_out"] == "12:00"
    assert mitsui["stay_times"]["observed_at"] == "2026-12-02"
    assert mitsui["room_snapshot"]["observed_at"] == "2026-11-19"
    assert len(mitsui["room_snapshot"]["rooms"]) == 14
    assert min(room["size_sqm"] for room in mitsui["room_snapshot"]["rooms"]) == 21
    assert max(room["size_sqm"] for room in mitsui["room_snapshot"]["rooms"]) == 60.4
    assert "大浴場" in mitsui["facility_notes"]["zh"]
    for lang in ("zh", "en", "ja"):
        assert "18:30" in mitsui["facility_notes"][lang]
        assert "1,000" in mitsui[f"service_charge_note_{lang}"]
    assert mitsui.get("service_charge_percent") is None
    assert mitsui["service_charge_source_type"] == "pending"
    assert mitsui["service_charge_source_url"] == "https://www.gardenhotels.co.jp/taipei-zhongxiao/eng/faq/"
    assert mitsui["service_charge_source_url"] in mitsui["source_urls"]
    assert "https://www.gardenhotels.co.jp/tw/other/clause-tw/" in mitsui["source_urls"]
    assert "six months" in mitsui["stay_times"]["notes"]["en"]
    assert "statutory taxes" in mitsui["service_charge_note_en"]
    capella = by_id["capella_taipei"]
    seasonal = {venue["name"]: venue for venue in capella["restaurants"]}
    for name in ("Mizue", "Ember 28", "Plume"):
        venue = seasonal[name]
        assert venue["source_type"] == "official"
        assert venue["source_url"] in capella["source_urls"]
        assert all(venue[f"type_{lang}"] for lang in ("zh", "en", "ja"))
    assert "2027/01/01–03" in seasonal["Mizue"]["type_zh"]
    assert "10 sets per day" in seasonal["Plume"]["type_en"]
    assert capella.get("service_charge_percent") is None
    assert capella["service_charge_source_type"] == "pending"
    assert capella["service_charge_source_url"] in capella["source_urls"]
    assert "Wellness guide" in capella["service_charge_note_en"] and "10%" in capella["service_charge_note_en"]
    assert {key: value for key, value in mitsui["lounge"].items() if not key.startswith("access_")} == {
        "available": True,
        "name": "Guest Lounge",
        "kind": "guest_lounge",
        "hours": "06:00-24:00",
        "source_type": "official",
        "source_url": "https://www.gardenhotels.co.jp/taipei-zhongxiao/eng/facility/",
        "observed_at": "2026-12-02",
    }
    faq = "https://www.gardenhotels.co.jp/taipei-zhongxiao/tw/faq/"
    assert mitsui["stay_times"]["source_url"] == faq
    assert "full room rate" in mitsui["stay_times"]["notes"]["en"]
    assert "second-floor" in mitsui["lounge"]["access_en"]
    assert mitsui["facilities"] == {
        "pool": False, "fitness": False, "spa": None, "sauna": None, "steam_room": None,
    }
    for facility in ("pool", "fitness"):
        assert mitsui["facilities_evidence"][facility]["source_type"] == "official"
        assert mitsui["facilities_evidence"][facility]["source_url"] == faq
    assert faq in mitsui["source_urls"]
    assert any("/taipei-zhongxiao/tw/room/" in url for url in mitsui["source_urls"])
    assert any("mgh-mitsui-garden-taipei-zhongxiao" in url for url in mitsui["source_urls"])
    assert "3 間無障礙客房" in mitsui["facility_notes"]["zh"]
    assert "three accessible rooms" in mitsui["facility_notes"]["en"]
    assert "reserve them by phone" in mitsui["facility_notes"]["en"]
    assert "3室" in mitsui["facility_notes"]["ja"]
    assert "https://www.gardenhotels.co.jp/taipei-zhongxiao/eng/faq/" in mitsui["source_urls"]


    doubletree = by_id["doubletree_taipei_zhongshan"]
    assert doubletree["verified_at"] == "2026-11-21"
    assert doubletree["room_inventory"] == 106
    la_salle = doubletree["lounge"]
    assert la_salle["kind"] == "lobby_lounge"
    assert la_salle["source_type"] == "official"
    assert la_salle["source_url"] in doubletree["source_urls"]
    assert la_salle["observed_at"] == "2026-12-01"
    assert la_salle["hours"] == "11:00–23:00"
    assert all(
        all(time in la_salle[f"access_{lang}"] for time in ("21:00", "22:30"))
        for lang in ("zh", "en", "ja")
    )
    assert doubletree["stay_times"]["source_type"] == "official"
    stay = doubletree["stay_times"]
    assert stay["observed_at"] == "2026-12-03"
    assert stay["source_url"] == "https://www.hilton.com/en/hotels/tsatpdi-doubletree-taipei-zhongshan/"
    assert all("18" in note and "12" in note for note in stay["notes"].values())
    assert "cannot be reserved" in stay["notes"]["en"]
    assert doubletree["facilities"]["fitness"] is True
    assert "免費自助停車" in doubletree["facility_notes"]["zh"]
    assert any("/hotel-info/" in url for url in doubletree["source_urls"])
    fitness = doubletree["facilities_evidence"]["fitness"]
    assert fitness["source_type"] == "official"
    assert fitness["source_url"] in doubletree["source_urls"]
    for note in doubletree["facility_notes"].values():
        assert "07:00" in note and "10:00" in note
    assert "Cribs are available." in doubletree["facility_notes"]["en"]
    assert "does not include in-and-out privileges" in doubletree["facility_notes"]["en"]
    assert doubletree["room_snapshot"]["source_type"] == "ota"
    assert {room["size_sqm"] for room in doubletree["room_snapshot"]["rooms"]} == {33, 36, 46, 60}
    courtyard_downtown = by_id["courtyard_taipei_downtown"]
    assert courtyard_downtown["verified_at"] == "2026-11-21"
    assert courtyard_downtown["room_inventory"] == 227
    assert courtyard_downtown["service_charge_percent"] == 10
    assert courtyard_downtown["stay_times"]["check_in"] == "15:00"
    assert courtyard_downtown["stay_times"]["check_out"] == "12:00"
    assert courtyard_downtown["stay_times"]["source_type"] == "official"
    assert "marriott.com" in courtyard_downtown["stay_times"]["source_url"]
    assert courtyard_downtown["room_snapshot"]["observed_at"] == "2026-11-21"
    assert courtyard_downtown["lounge"]["source_type"] == "official"
    lounge = courtyard_downtown["lounge"]
    assert lounge["observed_at"] == "2026-12-03"
    assert lounge["hours"] == "10:30–22:00"
    assert lounge["source_url"] in courtyard_downtown["source_urls"]
    for lang in ("zh", "en", "ja"):
        assert all(term in lounge[f"access_{lang}"] for term in ("12", "17:30", "21:30"))
    assert courtyard_downtown["facilities_evidence"]["fitness"]["source_url"] in courtyard_downtown["source_urls"]
    assert "check-in age of 20" in courtyard_downtown["stay_times"]["notes"]["en"]
    assert "06:00" in courtyard_downtown["facility_notes"]["zh"]
    assert "23:00" in courtyard_downtown["facility_notes"]["zh"]
    assert len(courtyard_downtown["room_snapshot"]["rooms"]) == 6
    assert max(room["size_sqm"] for room in courtyard_downtown["room_snapshot"]["rooms"]) == 119
    landis = by_id["the_landis_taipei"]
    assert landis["room_inventory"] == 219
    assert landis["service_charge_percent"] == 10
    stay = landis["stay_times"]
    assert stay["extra_bed_evidence"]["source_url"].endswith("/room-detail/executive-suite")
    assert stay["extra_bed_evidence"]["source_url"] in landis["source_urls"]
    assert landis["service_charge_source_url"] in landis["source_urls"]
    for lang in ("zh", "en", "ja"):
        assert all(term in stay["notes"][lang] for term in ("1,300", "1,600", "15.5%"))
        assert "5.5%" in landis[f"service_charge_note_{lang}"]
    assert landis["stay_times"]["check_in"] == "15:00"
    assert landis["stay_times"]["check_out"] == "11:00"
    assert [room["size_sqm"] for room in landis["room_snapshot"]["rooms"]] == [26, 43, 53, 56]
    assert landis["lounge"] == {
        "available": True,
        "name": "Proust Lounge",
        "kind": "room_category_lounge",
        "source_type": "ota",
        "source_platform": "expedia_group",
        "source_url": "https://tw.hotels.com/ho171084/tai-bei-ya-dou-li-zhi-da-fan-dian-tai-bei-tai-wan/?chkin=2027-01-12&chkout=2027-01-13&rm1=a2&top_cur=TWD",
        "observed_at": "2026-10-17",
    }
    assert "OTA evidence" in landis["facility_notes"]["en"]
    taipei_garden = by_id["taipei_garden_hotel"]
    assert taipei_garden["verified_at"] == "2026-11-16"
    assert taipei_garden["room_inventory"] == 241
    assert taipei_garden["service_charge_percent"] == 10
    assert taipei_garden["stay_times"]["check_in"] == "15:00"
    assert taipei_garden["stay_times"]["check_out"] == "12:00"
    assert len(taipei_garden["room_snapshot"]["rooms"]) == 7
    assert [room["size_sqm"] for room in taipei_garden["room_snapshot"]["rooms"]] == [22, 25, 25, 25, 25, 43, 63]
    assert [room["name_ja"] for room in taipei_garden["room_snapshot"]["rooms"]] == [
        "プレミア・ダブルルーム",
        "プレミア・ファミリールーム",
        "プレミア・トリプルルーム",
        "プレミア・クワッドルーム",
        "ラグジュアリールーム",
        "デラックス・スイート",
        "ガーデンスイート",
    ]
    assert taipei_garden["room_snapshot"]["observed_at"] == "2026-11-16"
    assert taipei_garden["facilities"]["fitness"] is True
    assert taipei_garden["facilities"]["spa"] is True
    assert taipei_garden["facilities"]["steam_room"] is None
    spa = taipei_garden["facilities_evidence"]["spa"]
    assert spa["source_type"] == "official"
    assert spa["source_url"] == "https://www.taipeigarden.com.tw/garden-spa/"
    assert spa["source_url"] in taipei_garden["source_urls"]
    assert "private treatment rooms" in taipei_garden["facility_notes"]["en"]
    assert "one-hour slots" in taipei_garden["facility_notes"]["en"]
    assert all("07:00" in note for note in taipei_garden["facility_notes"].values())
    assert taipei_garden["facilities"]["pool"] is None
    assert taipei_garden["lounge"] == {
        "available": None,
        "name": None,
        "kind": "unknown",
    }
    assert "06:00–22:00" in taipei_garden["facility_notes"]["zh"]
    assert "Happy Hour" in taipei_garden["facility_notes"]["en"]
    assert "饗聚廚房" in taipei_garden["facility_notes"]["zh"]
    caesar_taipei = by_id["caesar_park_taipei"]
    assert caesar_taipei["verified_at"] == "2026-11-16"
    assert caesar_taipei["room_inventory"] == 478
    assert caesar_taipei["service_charge_percent"] is None
    assert caesar_taipei["service_charge_source_type"] == "pending"
    assert caesar_taipei["service_charge_source_url"] == "https://taipei.caesarpark.com.tw/room-detail/DeluxeRoom/"
    assert caesar_taipei["service_charge_source_url"] in caesar_taipei["source_urls"]
    assert len(caesar_taipei["room_snapshot"]["rooms"]) == 9
    assert caesar_taipei["redevelopment"]["status"] == "operating_redevelopment_planned"
    assert caesar_taipei["redevelopment"]["formal_filing_date"] == "2026-05-21"
    assert caesar_taipei["redevelopment"]["site_area_sqm"] == 4252.0
    assert caesar_taipei["redevelopment"]["planned_structure"] == (
        "SC, 52 floors above ground / 6 basement floors"
    )
    assert caesar_taipei["redevelopment"]["timeline_confidence"] == (
        "planning_estimate_not_approved"
    )
    assert "仍營運中" in caesar_taipei["facility_notes"]["zh"]
    miramar = by_id["miramar_garden_taipei"]
    assert miramar["lounge"]["source_type"] == "official"
    assert miramar["lounge"]["access_source_url"] in miramar["source_urls"]
    assert all("18:00" in miramar["lounge"][key] for key in ("access_zh", "access_en", "access_ja"))
    assert miramar["facilities_evidence"]["steam_room"]["source_url"] == miramar["lounge"]["source_url"]
    assert miramar["room_inventory"] == 203
    assert miramar["service_charge_percent"] == 10
    assert miramar["verified_at"] == "2026-12-04"
    assert any("booking.com/hotel/tw/miramar-garden" in url for url in miramar["source_urls"])
    assert miramar["stay_times"]["check_in"] == "15:00"
    assert miramar["stay_times"]["check_out"] == "11:00"
    assert len(miramar["room_snapshot"]["rooms"]) == 11
    assert miramar["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": None,
        "sauna": True,
        "steam_room": True,
    }
    assert miramar["lounge"]["available"] is True
    howard = by_id["howard_plaza_taipei"]
    assert howard["verified_at"] == "2026-11-13"
    assert howard["room_inventory"] == 606
    assert howard["restaurant_count"] == 7
    assert howard["restaurant_count_source_type"] == "official"
    assert howard["restaurant_count_source_url"].endswith(
        "/zh_TW/HotelBusiness/93/About"
    )
    assert howard["stay_times"]["check_in"] == "15:00"
    assert howard["stay_times"]["check_out"] == "12:00"
    assert len(howard["room_snapshot"]["rooms"]) == 3
    assert howard["room_snapshot"]["rooms"][0]["size_sqm_min"] == 20
    assert howard["room_snapshot"]["rooms"][2]["size_sqm_max"] == 27
    assert howard["facilities"]["pool"] is True
    assert howard["facilities"]["fitness"] is True
    assert howard["facilities"]["sauna"] is True
    assert "館內 7 間餐廳" in howard["facility_notes"]["zh"]
    assert "2026 全年度暫停開放" in howard["facility_notes"]["zh"]
    assert howard["lounge"]["available"] is True
    assert howard["lounge"]["name"] == "Rosewood Club"
    assert howard["lounge"]["kind"] == "executive_club"
    assert howard["lounge"]["source_url"] == "https://page.line.me/xat.0000135774.fpp"
    gaia = by_id["the_gaia_taipei"]
    assert "光陰部落藏書閣" in gaia["facility_notes"]["zh"]
    assert "24 hours" in gaia["facility_notes"]["en"]
    assert gaia["lounge"]["available"] is None
    assert not any("HotelBusiness/95" in url for url in howard["source_urls"])
    le_meridien_taichung = by_id["le_meridien_taichung"]
    assert le_meridien_taichung["verified_at"] == "2026-11-20"
    assert le_meridien_taichung["room_inventory"] == 228
    assert le_meridien_taichung["service_charge_percent"] is None
    assert "不依餐飲規則或市場慣例推定" in le_meridien_taichung["service_charge_note_zh"]
    assert le_meridien_taichung["stay_times"]["check_in"] == "16:00"
    assert le_meridien_taichung["stay_times"]["check_out"] == "12:00"
    assert le_meridien_taichung["stay_times"]["source_url"].endswith("/booking/")
    assert all("18" in note for note in le_meridien_taichung["stay_times"]["notes"].values())
    assert "accompanied by an adult" in le_meridien_taichung["stay_times"]["notes"]["en"]
    assert le_meridien_taichung["room_snapshot"]["observed_at"] == "2026-11-20"
    assert len(le_meridien_taichung["room_snapshot"]["rooms"]) == 10
    assert [room["size_sqm"] for room in le_meridien_taichung["room_snapshot"]["rooms"]] == [45, 45, 45, 45, 45, 45, 45, 103, 140, 270]
    assert le_meridien_taichung["facilities"]["pool"] is True
    assert le_meridien_taichung["facilities"]["fitness"] is True
    assert le_meridien_taichung["facilities"]["sauna"] is True
    assert le_meridien_taichung["facilities"]["steam_room"] is True
    assert le_meridien_taichung["facilities"]["spa"] is None
    steam_evidence = le_meridien_taichung["facilities_evidence"]["steam_room"]
    assert steam_evidence["source_type"] == "official"
    assert steam_evidence["source_url"].endswith("/news-detail/420/")
    assert steam_evidence["source_url"] in le_meridien_taichung["source_urls"]
    for lang, closure in (("zh", "暫停開放"), ("en", "temporarily closed"), ("ja", "一時休止中")):
        assert closure in le_meridien_taichung["facility_notes"][lang]
        access = le_meridien_taichung["lounge"][f"access_{lang}"]
        assert all(time in access for time in ("14:00", "22:00", "17:30", "19:30"))
    schedule_evidence = le_meridien_taichung["lounge"]["service_schedule_evidence"]
    assert schedule_evidence["source_type"] == "official"
    assert schedule_evidence["source_url"].endswith("/news-detail/138/")
    assert schedule_evidence["source_url"] in le_meridien_taichung["source_urls"]
    assert le_meridien_taichung["lounge"]["available"] is True
    assert le_meridien_taichung["lounge"]["source_type"] == "official"
    assert le_meridien_taichung["lounge"]["observed_at"] == "2026-11-20"
    suite_evidence = le_meridien_taichung["lounge"]["suite_access_evidence"]
    assert suite_evidence["source_type"] == "official"
    assert set(suite_evidence["source_urls"]) <= set(le_meridien_taichung["source_urls"])
    assert "Royal suites" in le_meridien_taichung["lounge"]["access_en"]
    assert le_meridien_taichung["facilities_evidence"]["pool"]["source_url"].endswith("/news-detail/swimmingpool/")
    assert all("13:30" in note for note in le_meridien_taichung["facility_notes"].values())
    millennium_taichung = by_id["millennium_taichung"]
    assert millennium_taichung["room_inventory"] == 243
    assert millennium_taichung["service_charge_percent"] == 10
    assert millennium_taichung["service_charge_source_type"] == "official"
    price_list = "https://www.millenniumtaichung.com.tw/room/price.php?index_id=4"
    assert millennium_taichung["service_charge_source_url"] == price_list
    assert price_list in millennium_taichung["source_urls"]
    assert "5% tax" in millennium_taichung["service_charge_note_en"]
    assert millennium_taichung["stay_times"]["check_in"] == "15:00"
    assert millennium_taichung["stay_times"]["check_out"] == "12:00"
    stay = millennium_taichung["stay_times"]
    assert stay["source_url"] in millennium_taichung["source_urls"]
    assert "minimum age to register is 18" in stay["notes"]["en"]
    assert "half-day charge" in stay["notes"]["en"]
    assert all("17:00" in note for note in stay["notes"].values())
    assert len(millennium_taichung["room_snapshot"]["rooms"]) == 9
    assert [room["size_sqm"] for room in millennium_taichung["room_snapshot"]["rooms"]] == [32, 36, 36, 53, 77, 77, 53, 98, 168]
    assert millennium_taichung["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": None,
        "sauna": True,
        "steam_room": True,
    }
    steam = millennium_taichung["facilities_evidence"]["steam_room"]
    assert steam["source_type"] == "official"
    assert steam["source_url"].endswith("index_id=23")
    assert steam["source_url"] in millennium_taichung["source_urls"]
    assert all("06:00" in note and "12" in note for note in millennium_taichung["facility_notes"].values())
    lounge = millennium_taichung["lounge"]
    assert lounge["hours"] == "06:30–22:00"
    assert lounge["service_schedule_evidence"]["source_url"] in millennium_taichung["source_urls"]
    assert millennium_taichung["lounge"]["available"] is True
    the_lin_taichung = by_id["the_lin_taichung"]
    assert the_lin_taichung["room_inventory"] == 295
    assert the_lin_taichung["service_charge_percent"] == 10
    assert the_lin_taichung["stay_times"]["check_in"] == "15:00"
    assert the_lin_taichung["stay_times"]["check_out"] == "11:00"
    assert len(the_lin_taichung["room_snapshot"]["rooms"]) == 19
    assert min(room["size_sqm"] for room in the_lin_taichung["room_snapshot"]["rooms"]) == 43
    assert max(room["size_sqm"] for room in the_lin_taichung["room_snapshot"]["rooms"]) == 218
    assert the_lin_taichung["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": None,
        "sauna": True,
        "steam_room": True,
    }
    assert the_lin_taichung["lounge"]["available"] is True
    lin_lounge = the_lin_taichung["lounge"]
    assert lin_lounge["source_type"] == "official"
    assert lin_lounge["source_url"] == (
        "https://www.thelin.com.tw/%E6%9E%97%E9%85%92%E5%BA%97%E9%A4%90%E5%BB%B3%E8%A8%AD%E8%A8%88%E4%BB%8B%E7%B4%B9"
    )
    assert lin_lounge["source_url"] in the_lin_taichung["source_urls"]
    assert lin_lounge["observed_at"] == "2026-12-01"
    assert "年滿 5 歲" in lin_lounge["access_zh"]
    assert "Saturdays and Sundays only" in lin_lounge["access_en"]
    assert "土・日曜のみ" in lin_lounge["access_ja"]
    assert all("20:30" in lin_lounge[f"access_{lang}"] for lang in ("zh", "en", "ja"))
    the_amnis = by_id["silks_club_kaohsiung"]
    assert the_amnis["verified_at"] == "2026-11-17"
    assert the_amnis["room_inventory"] == 147
    assert the_amnis["restaurant_count"] == 4
    assert the_amnis["stay_times"]["check_in"] == "15:00"
    assert the_amnis["stay_times"]["check_out"] == "12:00"
    stay = the_amnis["stay_times"]
    assert stay["observed_at"] == "2026-12-03"
    assert stay["source_url"] in the_amnis["source_urls"]
    assert "aged 10 and older" in stay["notes"]["en"]
    assert "valet parking are complimentary" in stay["notes"]["en"]
    assert "accessible parking" in stay["notes"]["en"]
    assert all("2.1" in note for note in stay["notes"].values())
    assert the_amnis["room_snapshot"]["observed_at"] == "2026-11-17"
    assert len(the_amnis["room_snapshot"]["rooms"]) == 13
    assert min(room["size_sqm"] for room in the_amnis["room_snapshot"]["rooms"]) == 59
    assert max(room["size_sqm"] for room in the_amnis["room_snapshot"]["rooms"]) == 685
    assert the_amnis["facilities"]["pool"] is True
    assert the_amnis["facilities"]["fitness"] is True
    assert the_amnis["facilities"]["spa"] is True
    assert the_amnis["facilities"]["sauna"] is True
    assert the_amnis["facilities"]["steam_room"] is True
    assert the_amnis["facilities_evidence"].keys() == the_amnis["facilities"].keys()
    steam_evidence = the_amnis["facilities_evidence"]["steam_room"]
    assert steam_evidence == {
        "source_type": "official",
        "source_url": "https://www.theamnistlc.com/zh-tw/news/3/9/10",
        "observed_at": "2026-12-02",
    }
    assert all(item["source_url"] in the_amnis["source_urls"] for item in the_amnis["facilities_evidence"].values())
    assert all("13:30" in note for note in the_amnis["facility_notes"].values())
    assert the_amnis["lounge"]["available"] is None
    assert the_amnis["lounge"]["source_type"] == "official"
    assert the_amnis["lounge"]["observed_at"] == "2026-11-17"
    the_amnis_ja = {room["name_en"]: room["name_ja"] for room in the_amnis["room_snapshot"]["rooms"]}
    assert the_amnis_ja["Deluxe King"] == "デラックスキングルーム"
    assert the_amnis_ja["Deluxe Twin"] == "デラックスツインルーム"
    assert the_amnis_ja["Studio King"] == "スタジオキング"
    assert the_amnis_ja["Junior Suite Harbor"] == "ジュニアスイート: ハーバービュー"
    assert the_amnis_ja["Presidential Suite"] == "プレジデンシャルスイート"
    assert "service_charge_percent" not in the_amnis
    sheraton_grand = by_id["sheraton_grand_taipei"]
    assert sheraton_grand["verified_at"] == "2026-11-18"
    assert sheraton_grand["stay_times"]["observed_at"] == "2026-12-02"
    assert "/tpest-" in sheraton_grand["stay_times"]["source_url"]
    assert "/tpesi-" not in sheraton_grand["stay_times"]["source_url"]
    assert sheraton_grand["room_snapshot"]["observed_at"] == "2026-11-18"
    assert sheraton_grand["lounge"]["name"] == "Sheraton Club Lounge"
    assert sheraton_grand["lounge"]["source_type"] == "official"
    assert sheraton_grand["lounge"]["observed_at"] == "2026-12-01"
    tai_urban = by_id["tai_urban_resort"]
    assert tai_urban["room_inventory"] == 208
    assert tai_urban["restaurant_count"] == 6
    assert tai_urban["stay_times"]["check_in"] == "15:00"
    assert tai_urban["stay_times"]["check_out"] == "12:00"
    assert len(tai_urban["room_snapshot"]["rooms"]) == 26
    tai_urban_rooms = tai_urban["room_snapshot"]["rooms"]
    assert min(room.get("size_sqm_min", room.get("size_sqm")) for room in tai_urban_rooms) == 40
    assert max(room.get("size_sqm_max", room.get("size_sqm")) for room in tai_urban_rooms) == 93
    assert tai_urban["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": True,
        "sauna": None,
        "steam_room": None,
    }
    assert tai_urban["lounge"]["available"] is True
    assert tai_urban["service_charge_percent"] is None
    assert tai_urban["service_charge_source_type"] == "pending"
    assert tai_urban["verified_at"] == "2026-11-21"
    assert tai_urban["stay_times"]["observed_at"] == "2026-11-21"
    assert tai_urban["room_snapshot"]["observed_at"] == "2026-11-21"
    assert tai_urban["lounge"]["source_type"] == "official"
    assert tai_urban["lounge"]["observed_at"] == "2026-11-30"
    assert tai_urban["lounge"]["source_url"].endswith("/facility-detail/executiveBF/")
    assert "26th floor" in tai_urban["lounge"]["access_en"]
    assert "18:00" in tai_urban["lounge"]["access_en"]
    assert tai_urban["facilities_evidence"]["pool"]["source_url"].endswith("/facility-detail/infinity_pool/")
    for facility, suffix in (("fitness", "/en/facility-detail/23_gym/"), ("spa", "/facility/swisspa/")):
        evidence = tai_urban["facilities_evidence"][facility]
        assert evidence["source_type"] == "official"
        assert evidence["source_url"].endswith(suffix)
        assert evidence["source_url"] in tai_urban["source_urls"]
    for note in tai_urban["facility_notes"].values():
        assert "21:30" in note and "19:30" in note
    assert "Children under 14 may not use the fitness equipment" in tai_urban["facility_notes"]["en"]
    assert all("21:00" in note for note in tai_urban["facility_notes"].values())
    hotel_royal_hsinchu = by_id["hotel_royal_hsinchu"]
    assert hotel_royal_hsinchu["room_inventory"] == 208
    assert hotel_royal_hsinchu["service_charge_percent"] == 10
    assert hotel_royal_hsinchu["restaurant_count"] == 6
    assert hotel_royal_hsinchu["stay_times"]["check_in"] == "15:00"
    assert hotel_royal_hsinchu["stay_times"]["check_out"] == "11:00"
    stay = hotel_royal_hsinchu["stay_times"]
    assert "legal guardian" in stay["notes"]["en"]
    assert "subject to availability" in stay["notes"]["en"]
    assert "https://www.hotelroyal.com.tw/zh-tw/hsinchu/about/Directions" in hotel_royal_hsinchu["source_urls"]
    assert [room["size_sqm"] for room in hotel_royal_hsinchu["room_snapshot"]["rooms"]] == [36, 39, 43, 43, 40, 56]
    assert hotel_royal_hsinchu["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": True,
        "sauna": True,
        "steam_room": None,
    }
    assert hotel_royal_hsinchu["lounge"]["available"] is None
    assert "https://www.hotelroyal.com.tw/zh-tw/hsinchu/meeting/Venue" in hotel_royal_hsinchu["source_urls"]
    assert "6 樓貴賓廳列在宴會場地" in hotel_royal_hsinchu["facility_notes"]["zh"]
    assert "banquet venues" in hotel_royal_hsinchu["facility_notes"]["en"]
    assert "宴会場" in hotel_royal_hsinchu["facility_notes"]["ja"]
    sauna = hotel_royal_hsinchu["facilities_evidence"]["sauna"]
    assert sauna["source_type"] == "official"
    assert sauna["source_url"] == "https://www.hotelroyal.com.tw/zh-tw/hsinchu/Facility/1339"
    for note in hotel_royal_hsinchu["facility_notes"].values():
        assert all(time in note for time in ("06:30", "12:00", "13:30", "18:00", "22:00"))
        assert "1.2" in note
        assert "16" in note
    assert "https://www.hotelroyal.com.tw/zh-tw/hsinchu/Promotions/5985" in hotel_royal_hsinchu["source_urls"]
    assert "已含稅及服務費" in hotel_royal_hsinchu["service_charge_note_zh"]
    eda_royal = by_id["eda_royal"]
    assert eda_royal["room_inventory"] == 650
    assert eda_royal["service_charge_percent"] == 10
    assert eda_royal["restaurant_count"] == 5
    assert eda_royal["stay_times"]["check_in"] == "15:00"
    assert eda_royal["stay_times"]["check_out"] == "11:00"
    assert len(eda_royal["room_snapshot"]["rooms"]) == 13
    assert min(room["size_sqm"] for room in eda_royal["room_snapshot"]["rooms"]) == 36
    assert max(room["size_sqm"] for room in eda_royal["room_snapshot"]["rooms"]) == 321
    assert all(eda_royal["facilities"].values())
    assert eda_royal["lounge"]["available"] is True
    hilton_sinban = by_id["hilton_taipei_sinban"]
    assert hilton_sinban["room_inventory"] == 399
    assert hilton_sinban["restaurant_count"] == 3
    assert hilton_sinban["stay_times"]["check_in"] == "15:00"
    assert hilton_sinban["stay_times"]["check_out"] == "12:00"
    assert hilton_sinban["room_snapshot"]["source_type"] == "ota"
    assert hilton_sinban["room_snapshot"]["observed_at"] == "2026-10-06"
    assert len(hilton_sinban["room_snapshot"]["rooms"]) == 13
    assert hilton_sinban["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": True,
        "sauna": None,
        "steam_room": None,
    }
    assert hilton_sinban["lounge"]["available"] is True
    lounge = hilton_sinban["lounge"]
    assert lounge["source_type"] == "official"
    assert lounge["source_url"] in hilton_sinban["source_urls"]
    assert all("27" in lounge[f"access_{lang}"] for lang in ("zh", "en", "ja"))
    assert "hours" not in lounge
    assert set(hilton_sinban["facilities_evidence"]) == {"pool", "fitness", "spa"}
    assert all(item["source_url"] in hilton_sinban["source_urls"] for item in hilton_sinban["facilities_evidence"].values())
    spa_evidence = hilton_sinban["facilities_evidence"]["spa"]
    assert spa_evidence["source_type"] == "official_operator"
    assert spa_evidence["source_url"] == "https://www.regalclubspa.com.tw/locations"
    assert "https://www.caesarpark.com.tw/location-detail/hilton-taipei-sinban/" in hilton_sinban["source_urls"]
    assert "around 40 sq m" in hilton_sinban["facility_notes"]["en"]
    assert "half price" in hilton_sinban["stay_times"]["notes"]["en"]
    assert "NT$413 under that voucher" in hilton_sinban["stay_times"]["notes"]["en"]
    assert "https://www.caesarpark.com.tw/bookingshopping-detail/2026ITFday/" in hilton_sinban["source_urls"]
    assert "on-site EV charging" in hilton_sinban["facility_notes"]["en"]
    assert hilton_sinban["stay_times"]["source_url"] in hilton_sinban["source_urls"]
    presidential = hilton_sinban["room_snapshot"]["rooms"][-1]
    assert presidential["size_sqm_min"] == 146
    assert presidential["size_sqm_max"] == 185
    caesar_banqiao = by_id["caesar_park_banqiao"]
    assert caesar_banqiao["room_inventory"] == 400
    assert caesar_banqiao["restaurant_count"] == 4
    assert caesar_banqiao["stay_times"]["check_in"] == "15:00"
    assert caesar_banqiao["stay_times"]["check_out"] == "12:00"
    assert caesar_banqiao["room_snapshot"]["source_type"] == "official"
    assert caesar_banqiao["room_snapshot"]["observed_at"] == "2026-10-06"
    assert len(caesar_banqiao["room_snapshot"]["rooms"]) == 9
    assert {room["size_sqm"] for room in caesar_banqiao["room_snapshot"]["rooms"]} == {
        40,
        45,
        50,
        60,
        265,
    }
    assert caesar_banqiao["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": None,
        "sauna": None,
        "steam_room": None,
    }
    assert caesar_banqiao["lounge"]["available"] is True
    assert "Prestige Lounge" in caesar_banqiao["lounge"]["name"]
    assert caesar_banqiao["lounge"]["hours"] == "10:00–21:30"
    assert "2027/01/18–01/28" in caesar_banqiao["facility_notes"]["zh"]
    assert "NT$2,000" in caesar_banqiao["stay_times"]["notes"]["en"]
    assert caesar_banqiao.get("service_charge_percent") is None
    fleur = by_id["fleur_de_chine"]
    assert fleur["room_inventory"] == 207
    assert fleur["service_charge_percent"] == 10
    assert fleur["restaurant_count"] == 6
    assert fleur["stay_times"]["check_in"] == "15:00"
    assert fleur["stay_times"]["check_out"] == "11:00"
    assert fleur["room_snapshot"]["source_type"] == "official"
    assert fleur["room_snapshot"]["observed_at"] == "2026-10-06"
    assert len(fleur["room_snapshot"]["rooms"]) == 18
    assert min(
        room.get("size_sqm", room.get("size_sqm_min"))
        for room in fleur["room_snapshot"]["rooms"]
    ) == 42
    assert max(
        room.get("size_sqm", room.get("size_sqm_max"))
        for room in fleur["room_snapshot"]["rooms"]
    ) == 331
    assert fleur["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": True,
        "sauna": True,
        "steam_room": None,
    }
    assert fleur["lounge"]["available"] is True
    lounge = fleur["lounge"]
    assert lounge["name"] == "雲水行政酒廊 Ciao Club"
    assert lounge["source_type"] == "official"
    assert lounge["source_url"] in fleur["source_urls"]
    for lang in ("zh", "en", "ja"):
        assert all(term in lounge[f"access_{lang}"] for term in ("10", "15:00", "13:00"))
        assert all(term in lounge[f"benefits_{lang}"] for term in ("10:30", "14:00", "23:00"))
    shangrila_tainan = by_id["shangrila_tainan"]
    assert shangrila_tainan["room_inventory"] == 331
    assert shangrila_tainan["service_charge_percent"] is None
    assert shangrila_tainan["service_charge_source_type"] == "pending"
    assert shangrila_tainan["service_charge_source_url"] == "https://www.shangri-la.com/tc/tainan/fareasternplazashangrila/dining/restaurants/cafe-at-far-eastern/"
    assert shangrila_tainan["service_charge_source_url"] in shangrila_tainan["source_urls"]
    assert shangrila_tainan["restaurant_count"] == 4
    assert shangrila_tainan["stay_times"]["check_in"] == "15:00"
    assert shangrila_tainan["stay_times"]["check_out"] == "12:00"
    assert shangrila_tainan["room_snapshot"]["source_type"] == "official"
    assert shangrila_tainan["room_snapshot"]["observed_at"] == "2026-10-06"
    assert len(shangrila_tainan["room_snapshot"]["rooms"]) == 10
    assert min(
        room.get("size_sqm", room.get("size_sqm_min"))
        for room in shangrila_tainan["room_snapshot"]["rooms"]
    ) == 39
    assert max(
        room.get("size_sqm", room.get("size_sqm_max"))
        for room in shangrila_tainan["room_snapshot"]["rooms"]
    ) == 196
    assert all(shangrila_tainan["facilities"].values())
    assert shangrila_tainan["lounge"]["available"] is True
    assert "Horizon Club" in shangrila_tainan["lounge"]["name"]
    silks_yilan = by_id["silks_place_yilan"]
    assert silks_yilan["room_inventory"] == 193
    assert "service_charge_percent" not in silks_yilan
    assert silks_yilan["restaurant_count"] == 2
    assert silks_yilan["stay_times"]["check_in"] == "15:00"
    assert silks_yilan["stay_times"]["check_out"] == "11:00"
    assert silks_yilan["room_snapshot"]["source_type"] == "ota"
    assert silks_yilan["room_snapshot"]["observed_at"] == "2026-10-06"
    assert len(silks_yilan["room_snapshot"]["rooms"]) == 11
    assert min(
        room.get("size_sqm", room.get("size_sqm_min"))
        for room in silks_yilan["room_snapshot"]["rooms"]
    ) == 36
    assert max(
        room.get("size_sqm", room.get("size_sqm_max"))
        for room in silks_yilan["room_snapshot"]["rooms"]
    ) == 80
    assert silks_yilan["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": None,
        "sauna": True,
        "steam_room": True,
    }
    silks_yilan_lounge = silks_yilan["lounge"]
    assert silks_yilan_lounge["available"] is True
    assert silks_yilan_lounge["name"] == "趣七樓"
    assert silks_yilan_lounge["kind"] == "guest_living_room"
    assert silks_yilan_lounge["source_url"] in silks_yilan["source_urls"]
    assert "Executive lounge access remains unverified" in silks_yilan_lounge["access_en"]
    assert "if(lounge.kind==='guest_living_room')return T[lang].guestSpaceShort;" in html
    crowne_tainan = by_id["crowne_plaza_tainan"]
    assert crowne_tainan["room_inventory"] == 231
    assert "service_charge_percent" not in crowne_tainan
    assert crowne_tainan["restaurant_count"] == 4
    assert crowne_tainan["stay_times"]["check_in"] == "15:00"
    assert crowne_tainan["stay_times"]["check_out"] == "11:00"
    assert crowne_tainan["room_snapshot"]["source_type"] == "official"
    assert crowne_tainan["room_snapshot"]["observed_at"] == "2026-10-06"
    assert len(crowne_tainan["room_snapshot"]["rooms"]) == 16
    assert min(room["size_sqm"] for room in crowne_tainan["room_snapshot"]["rooms"]) == 40
    assert max(room["size_sqm"] for room in crowne_tainan["room_snapshot"]["rooms"]) == 182
    assert crowne_tainan["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": None,
        "sauna": True,
        "steam_room": None,
    }
    assert crowne_tainan["lounge"]["available"] is True
    assert "Crowne Plaza" in crowne_tainan["lounge"]["name"]
    formosa_yacht = by_id["formosa_yacht_resort"]
    assert formosa_yacht["room_inventory"] == 237
    assert formosa_yacht["stay_times"] == {
        "check_in": "16:00",
        "check_out": "12:00",
        "source_type": "official",
        "source_url": "https://www.formosayacht.com.tw/booking/",
    }
    assert formosa_yacht["service_charge_percent"] == 10
    assert formosa_yacht["service_charge_source_type"] == "official"
    assert formosa_yacht["service_charge_source_url"] == "https://www.formosayacht.com.tw/room/"
    assert formosa_yacht["service_charge_source_url"] in formosa_yacht["source_urls"]
    assert formosa_yacht["restaurant_count"] == 3
    assert formosa_yacht["room_snapshot"]["source_type"] == "official"
    assert formosa_yacht["room_snapshot"]["observed_at"] == "2026-10-06"
    assert len(formosa_yacht["room_snapshot"]["rooms"]) == 9
    assert min(room["size_sqm"] for room in formosa_yacht["room_snapshot"]["rooms"]) == 40
    assert max(room["size_sqm"] for room in formosa_yacht["room_snapshot"]["rooms"]) == 152
    assert all(formosa_yacht["facilities"].values())
    assert formosa_yacht["lounge"]["available"] is None
    assert "春節及連假退房提前至 11:00" in formosa_yacht["facility_notes"]["zh"]
    silks_tainan = by_id["silks_place_tainan"]
    assert silks_tainan["room_inventory"] == 255
    assert "service_charge_percent" not in silks_tainan
    assert silks_tainan["restaurant_count"] == 9
    assert silks_tainan["stay_times"]["check_in"] == "16:00"
    assert silks_tainan["stay_times"]["check_out"] == "12:00"
    assert silks_tainan["room_snapshot"]["source_type"] == "official"
    assert silks_tainan["room_snapshot"]["observed_at"] == "2026-10-06"
    assert len(silks_tainan["room_snapshot"]["rooms"]) == 9
    assert min(room["size_sqm"] for room in silks_tainan["room_snapshot"]["rooms"]) == 39.7
    assert max(room["size_sqm"] for room in silks_tainan["room_snapshot"]["rooms"]) == 152.1
    assert silks_tainan["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": None,
        "sauna": None,
        "steam_room": None,
    }
    assert silks_tainan["lounge"]["available"] is True
    assert "Silks Lounge" in silks_tainan["lounge"]["name"]
    lalu = by_id["the_lalu_sun_moon_lake"]
    assert lalu["room_inventory"] == 96
    assert lalu["service_charge_percent"] is None
    assert lalu["service_charge_source_type"] == "pending"
    assert lalu["service_charge_source_url"] in lalu["source_urls"]
    assert all("10%" in lalu[f"service_charge_note_{lang}"] for lang in ("zh", "en", "ja"))
    assert lalu["restaurant_count"] == 5
    assert lalu["room_snapshot"]["source_type"] == "ota"
    assert lalu["room_snapshot"]["observed_at"] == "2026-10-06"
    assert len(lalu["room_snapshot"]["rooms"]) == 6
    assert min(room["size_sqm"] for room in lalu["room_snapshot"]["rooms"]) == 83
    assert max(room["size_sqm"] for room in lalu["room_snapshot"]["rooms"]) == 333
    assert lalu["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": True,
        "sauna": True,
        "steam_room": None,
    }
    assert lalu["lounge"]["available"] is None
    chihpen = by_id["hotel_royal_chihpen"]
    assert chihpen["room_inventory"] == 183
    assert chihpen["service_charge_percent"] is None
    assert chihpen["service_charge_source_type"] == "pending"
    assert chihpen["service_charge_source_url"] in chihpen["source_urls"]
    assert all("10%" in chihpen[f"service_charge_note_{lang}"] for lang in ("zh", "en", "ja"))
    assert chihpen["restaurant_count"] == 4
    assert chihpen["stay_times"] == {
        "check_in": "15:00",
        "check_out": "12:00",
        "source_type": "official",
        "source_url": "https://www.hotelroyal.com.tw/zh-tw/chihpen/Rooms",
    }
    assert chihpen["room_snapshot"]["source_type"] == "official"
    assert len(chihpen["room_snapshot"]["rooms"]) == 8
    assert min(room["size_sqm"] for room in chihpen["room_snapshot"]["rooms"]) == 29
    assert max(room["size_sqm"] for room in chihpen["room_snapshot"]["rooms"]) == 85
    assert chihpen["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": True,
        "sauna": True,
        "steam_room": True,
    }
    announcement = "https://www.hotelroyal.com.tw/zh-tw/chihpen/about/Announcement/5963"
    for facility in ("sauna", "steam_room"):
        assert chihpen["facilities_evidence"][facility] == {
            "source_type": "official",
            "source_url": announcement,
            "observed_at": "2026-12-02",
        }
    assert announcement in chihpen["source_urls"]
    assert "https://www.hotelroyal.com.tw/zh-tw/chihpen/Facility/1052" in chihpen["source_urls"]
    assert chihpen["lounge"]["available"] is None
    mu_jiaoxi = by_id["mu_jiaoxi_reserve"]
    assert mu_jiaoxi["room_inventory"] == 190
    assert mu_jiaoxi["service_charge_percent"] == 10
    assert mu_jiaoxi["service_charge_source_type"] == "official"
    assert mu_jiaoxi["service_charge_source_url"] in mu_jiaoxi["source_urls"]
    assert all("10%" in mu_jiaoxi[f"service_charge_note_{lang}"] for lang in ("zh", "en", "ja"))
    assert mu_jiaoxi["restaurant_count"] == 4
    assert mu_jiaoxi["verified_at"] == "2026-11-06"
    assert mu_jiaoxi["stay_times"] == {
        "check_in": "15:00",
        "check_out": "11:00",
        "source_type": "official",
        "source_url": "https://www.muhotels.com/p/zh-tw/pages/Check-In-Info",
    }
    assert mu_jiaoxi["room_snapshot"]["source_type"] == "official"
    assert len(mu_jiaoxi["room_snapshot"]["rooms"]) == 7
    assert min(room["size_sqm"] for room in mu_jiaoxi["room_snapshot"]["rooms"]) == 39.7
    assert max(room["size_sqm"] for room in mu_jiaoxi["room_snapshot"]["rooms"]) == 297.5
    assert mu_jiaoxi["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": None,
        "sauna": None,
        "steam_room": None,
    }
    assert mu_jiaoxi["lounge"]["available"] is True
    assert "MU TOP" in mu_jiaoxi["lounge"]["name"]
    wyndham = by_id["wyndham_sun_moon_lake"]
    assert wyndham["room_inventory"] == 197
    assert wyndham["service_charge_percent"] is None
    assert wyndham["restaurant_count"] == 4
    assert wyndham["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": True,
        "sauna": True,
        "steam_room": None,
    }
    assert "溫泉三溫暖" in wyndham["facility_notes"]["zh"]
    assert wyndham["lounge"]["available"] is True
    assert wyndham["room_snapshot"]["source_type"] == "official"
    assert len(wyndham["room_snapshot"]["rooms"]) == 15
    assert min(room["size_sqm"] for room in wyndham["room_snapshot"]["rooms"]) == 36
    assert max(room["size_sqm"] for room in wyndham["room_snapshot"]["rooms"]) == 102
    four_points_penghu = by_id["four_points_penghu"]
    assert four_points_penghu["room_inventory"] == 331
    assert four_points_penghu["service_charge_percent"] is None
    assert four_points_penghu["restaurant_count"] == 5
    assert four_points_penghu["stay_times"] == {
        "check_in": "15:00",
        "check_out": "11:00",
        "source_type": "official",
        "source_url": "https://www.marriott.com/en-us/hotels/mzgfp-four-points-penghu/overview/",
    }
    assert four_points_penghu["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": None,
        "sauna": True,
        "steam_room": True,
    }
    assert len(four_points_penghu["room_snapshot"]["rooms"]) == 8
    assert four_points_penghu["room_snapshot"]["rooms"][-1]["size_sqm_max"] == 106
    grand_cosmos = by_id["grand_cosmos_ruisui"]
    assert grand_cosmos["room_inventory"] == 198
    assert grand_cosmos["service_charge_percent"] == 10
    assert grand_cosmos["service_charge_source_type"] == "official"
    assert grand_cosmos["service_charge_source_url"] in grand_cosmos["source_urls"]
    assert all("10%" in grand_cosmos[f"service_charge_note_{lang}"] for lang in ("zh", "en", "ja"))
    assert grand_cosmos["restaurant_count"] == 6
    assert grand_cosmos["stay_times"]["check_in"] == "15:00"
    assert grand_cosmos["stay_times"]["check_out"] == "11:00"
    assert grand_cosmos["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": True,
        "sauna": True,
        "steam_room": True,
    }
    assert len(grand_cosmos["room_snapshot"]["rooms"]) == 15
    assert max(room["size_sqm"] for room in grand_cosmos["room_snapshot"]["rooms"]) == 2148.7
    assert "facility_notes" in html
    gaia = by_id["the_gaia_taipei"]
    assert gaia["verified_at"] == "2026-11-21"
    assert gaia["room_inventory"] == 48
    assert gaia["service_charge_percent"] == 10
    assert gaia["stay_times"] == {
        "check_in": "15:00",
        "check_out": "11:00",
        "source_type": "official",
        "source_url": "https://www.thegaiahotel.com/news-detail/silver-2026/",
    }
    assert gaia["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": True,
        "sauna": True,
        "steam_room": True,
    }
    assert "大眾風呂" in gaia["facility_notes"]["zh"]
    assert len(gaia["restaurants"]) == 3
    assert [room["size_sqm"] for room in gaia["room_snapshot"]["rooms"]] == [33, 36, 43, 50, 66, 33]
    assert [room["name_ja"] for room in gaia["room_snapshot"]["rooms"]] == [
        "奇岩ルーム",
        "楓林ルーム",
        "雲集ルーム",
        "丹鳳ルーム",
        "ガイヤスイート",
        "ムスリムフレンドリールーム",
    ]
    grand_hotel = by_id["grand_hotel_taipei"]
    assert grand_hotel["verified_at"] == "2026-11-13"
    assert grand_hotel["room_inventory"] == 500
    assert grand_hotel["stay_times"]["source_type"] == "official"
    assert grand_hotel["service_charge_percent"] == 10
    assert len(grand_hotel["restaurants"]) == 6
    assert grand_hotel["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": None,
        "sauna": True,
        "steam_room": True,
    }
    assert grand_hotel["lounge"] == {
        "available": True,
        "name": "Prestige Lounge",
        "kind": "executive_lounge",
    }
    grand_hotel_rooms = grand_hotel["room_snapshot"]["rooms"]
    assert grand_hotel["room_snapshot"]["observed_at"] == "2026-11-13"
    assert len(grand_hotel_rooms) == 15
    assert min(room["size_sqm"] for room in grand_hotel_rooms) == 20
    assert max(room["size_sqm"] for room in grand_hotel_rooms) == 926
    grand_hotel_japanese_names = {
        room["name_en"]: room["name_ja"] for room in grand_hotel_rooms
    }
    expected_grand_hotel_japanese_names = {
        "Economy Room (Without Windows)": "エコノミールーム（窓なし）",
        "Deluxe Room": "デラックスルーム",
        "Prestige Deluxe Room": "プレステージデラックスルーム",
        "Horizon Room": "ホライゾンルーム",
        "Prestige Horizon Room": "プレステージホライゾンルーム",
        "Corner Suite": "コーナースィートルーム",
        "Prestige Corner Suite": "プレステージコーナースィートルーム",
    }
    assert all(
        grand_hotel_japanese_names[name] == japanese_name
        for name, japanese_name in expected_grand_hotel_japanese_names.items()
    )
    gracery = by_id["hotel_gracery_taipei"]
    assert gracery["facilities"]["pool"] is False
    assert gracery["facilities_evidence"]["pool"]["source_type"] == "official"
    assert gracery["facilities_evidence"]["pool"]["source_url"] == "https://tw.gracery.com/taipei/faq/"
    assert gracery["facilities"]["fitness"] is False
    assert gracery["facilities_evidence"]["fitness"]["source_type"] == "official"
    assert gracery["facilities_evidence"]["fitness"]["source_url"] == "https://tw.gracery.com/taipei/faq/"
    assert gracery["facilities"]["spa"] is None
    assert gracery["verified_at"] == "2026-11-17"
    assert gracery["room_inventory"] == 248
    gracery_stay = gracery["stay_times"]
    assert (gracery_stay["check_in"], gracery_stay["check_out"]) == ("15:00", "12:00")
    assert gracery_stay["source_type"] == "official"
    assert gracery_stay["source_url"] == "https://tw.gracery.com/taipei/faq/"
    assert gracery_stay["source_url"] in gracery["source_urls"]
    assert gracery_stay["observed_at"] == "2026-12-08"
    assert set(gracery_stay["notes"]) == {"zh", "en", "ja"}
    assert all(
        all(value in note for value in ("13:00", "15:00", "600"))
        for note in gracery_stay["notes"].values()
    )
    assert "附照片的有效證件" in gracery_stay["notes"]["zh"]
    assert "two children under 6" in gracery_stay["notes"]["en"]
    assert "6歳以上は大人と同条件" in gracery_stay["notes"]["ja"]
    assert "times?.notes?.[lang]" in html
    assert "${esc(note)}</li>" in html
    assert len(gracery["room_snapshot"]["rooms"]) == 19
    assert gracery["room_snapshot"]["observed_at"] == "2026-11-17"
    sized_gracery_rooms = [
        room for room in gracery["room_snapshot"]["rooms"] if "size_sqm" in room
    ]
    assert {room["size_sqm"] for room in sized_gracery_rooms} == {25, 26, 50}
    assert len(sized_gracery_rooms) == 19
    supplemented_rooms = {
        room["name_en"]: room["size_evidence"]
        for room in sized_gracery_rooms
        if room.get("size_evidence")
    }
    assert set(supplemented_rooms) == {
        "Times PARKING Collaboration Room (Double)",
        "Times PARKING Collaboration Room (Twin)",
        "Sakiyoken Collaboration Room (Double)",
        "Sakiyoken Collaboration Room (Twin)",
    }
    assert all(
        evidence["approximate"]
        and evidence["source_type"] == "ota"
        and evidence["source_url"] == "https://hotel.travel.rakuten.co.jp/overseas/grmPlanList.do?f_no=183008"
        and evidence["observed_at"] == "2026-11-30"
        for evidence in supplemented_rooms.values()
    )
    dimension = json.loads(
        Path("public/data/room_type_dimension.json").read_text(encoding="utf-8")
    )
    assert {
        room["name_en"]: room["size_evidence"]
        for room in dimension["room_types"]
        if room["hotel_id"] == "hotel_gracery_taipei" and room.get("size_evidence")
    } == supplemented_rooms
    assert "3 樓投幣式洗衣機" in gracery["facility_notes"]["zh"]
    assert any(
        room["name_ja"] == "スタンダードツインルーム"
        for room in gracery["room_snapshot"]["rooms"]
    )
    assert any("ge-la-si-li-tai-bei-fan-dian" in url for url in gracery["source_urls"])
    royal_nikko = by_id["royal_nikko_taipei"]
    assert royal_nikko["verified_at"] == "2026-11-20"
    assert royal_nikko["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": True,
        "sauna": True,
        "steam_room": None,
    }
    assert "泳池當季開放日期及蒸氣室仍待核實" in royal_nikko["facility_notes"]["zh"]
    assert "sauna cabinet" in royal_nikko["facility_notes"]["en"]
    assert "10:00–22:30" in royal_nikko["facility_notes"]["zh"]
    assert royal_nikko["lounge"]["hours"] == "14:00-21:00"
    assert royal_nikko["lounge"]["source_type"] == "official"
    brand_url = "https://okura.com/zh-hant/taiwan/taipei/hotel-royal-nikko-taipei/"
    for facility in ("pool", "fitness", "sauna"):
        evidence = royal_nikko["facilities_evidence"][facility]
        assert evidence["source_type"] == "official"
        assert evidence["source_url"] == brand_url
    assert "NT$200" in royal_nikko["lounge"]["access_en"]
    assert royal_nikko.get("service_charge_percent") is None
    capella = by_id["capella_taipei"]
    assert capella["verified_at"] == "2026-11-20"
    assert len(capella["restaurants"]) == 8
    assert capella["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": True,
        "sauna": True,
        "steam_room": True,
    }
    assert "14 樓" in capella["facility_notes"]["zh"]
    assert "24 hours" in capella["facility_notes"]["en"]
    assert capella["room_snapshot"]["observed_at"] == "2026-11-20"
    assert "34 間卓越客房" in capella["room_snapshot"]["count_note_zh"]
    capella_rooms = capella["room_snapshot"]["rooms"]
    assert len(capella_rooms) == 13
    assert min(room["size_sqm"] for room in capella_rooms) == 48
    assert max(room["size_sqm"] for room in capella_rooms) == 270
    capella_suite = next(room for room in capella_rooms if room["name_en"] == "Capella Suite")
    assert capella_suite["size_sqm"] == 228
    assert capella_suite["room_count"] == 2
    assert capella["lounge"]["access"] == "Registered hotel guests; complimentary refreshments"
    assert capella["lounge"]["source_type"] == "official"
    assert "https://capellahotels.com/en/capella-taipei/wellness" in capella["source_urls"]
    mo = by_id["mo_taipei"]
    assert mo["verified_at"] == "2026-11-20"
    assert mo["stay_times"]["observed_at"] == "2026-11-20"
    assert mo["lounge"]["name"] == "The Oriental Lounge"
    assert mo["lounge"]["hours"] == "07:00–21:00 daily"
    assert mo["lounge"]["source_type"] == "official"
    assert mo["lounge"]["observed_at"] == "2026-11-20"
    assert "16:00" in mo["lounge"]["benefits_zh"]
    assert "合計 15.5%" in mo["service_charge_note_zh"]
    assert "without separating" in mo["service_charge_note_en"]
    assert "24 小時" in mo["facility_notes"]["zh"]
    assert mo["room_snapshot"]["observed_at"] == "2026-10-07"
    assert "303 間" in mo["room_snapshot"]["count_note_zh"]
    assert "https://www.mandarinoriental.com/en/taipei/songshan/offers/plan-ahead" in mo["source_urls"]
    mo_rooms = mo["room_snapshot"]["rooms"]
    assert len(mo_rooms) == 15
    assert min(room["size_sqm"] for room in mo_rooms) == 55
    assert max(room["size_sqm"] for room in mo_rooms) == 376
    assert next(room for room in mo_rooms if room["name_en"] == "Club City Suite Connecting")["size_sqm"] == 141
    assert next(room for room in mo_rooms if room["name_en"] == "Club Premier Suite Connecting")["size_sqm"] == 243
    hilai_taipei = by_id["grand_hilai_taipei"]
    assert hilai_taipei["verified_at"] == "2026-11-20"
    assert hilai_taipei["facilities"]["pool"] is True
    assert hilai_taipei["lounge"]["name"] == "VIP Lounge (25F)"
    assert hilai_taipei["lounge"]["location"] == "25F"
    assert hilai_taipei["lounge"]["source_type"] == "official"
    assert hilai_taipei["lounge"]["observed_at"] == "2026-11-20"
    assert "17:00–20:30" in hilai_taipei["lounge"]["benefits_zh"]
    assert "25×12.5" in hilai_taipei["facility_notes"]["zh"]
    assert "06:30–21:30" in hilai_taipei["facility_notes"]["zh"]
    assert hilai_taipei["room_snapshot"]["observed_at"] == "2026-11-20"
    assert "425 間" in hilai_taipei["room_snapshot"]["count_note_zh"]
    hilai_taipei_rooms = hilai_taipei["room_snapshot"]["rooms"]
    assert len(hilai_taipei_rooms) == 9
    assert min(room["size_sqm"] for room in hilai_taipei_rooms) == 31
    assert max(room["size_sqm"] for room in hilai_taipei_rooms) == 521
    assert hilai_taipei["service_charge_percent"] == 10
    assert hilai_taipei["service_charge_source_type"] == "official"
    assert "https://taipei.grand-hilai.com.tw/facilities/" in hilai_taipei["source_urls"]
    okura = by_id["okura_prestige_taipei"]
    venues = {venue["name"]: venue for venue in okura["restaurants"]}
    for name in ("Yamazato", "Toh Ka Lin", "The Continental Room"):
        assert venues[name]["source_type"] == "official"
        assert venues[name]["source_url"] in okura["source_urls"]
    assert "前一日 21:00" in venues["Yamazato"]["type_zh"]
    assert "06:30–10:00" in venues["The Continental Room"]["type_en"]
    assert okura["verified_at"] == "2026-12-14"
    assert okura["room_inventory"] == 208
    assert len(okura["restaurants"]) == 5
    assert "Technogym" in okura["facility_notes"]["zh"]
    assert okura["stay_times"]["observed_at"] == "2026-11-20"
    assert okura["room_snapshot"]["observed_at"] == "2026-11-20"
    assert "2027 年 3 月 9 日至 15 日" in okura["facility_notes"]["zh"]
    assert any("news-detail/447/" in url for url in okura["source_urls"])
    assert "208 間" in okura["room_snapshot"]["count_note_zh"]
    assert "https://www.taiwanstay.net.tw/TSA/web_page/TSA020200.jsp?hohi_id=824&lang2=cn" in okura["source_urls"]
    okura_facilities = okura["facilities_evidence"]
    assert set(okura_facilities) == {"pool", "fitness", "spa", "sauna", "steam_room"}
    assert okura_facilities["spa"]["source_url"].endswith("/fac-detail/spa-massage/")
    assert okura_facilities["steam_room"]["source_url"].endswith("/fac-detail/sauna/")
    assert all("21:30" in note and "19:00" in note for note in okura["facility_notes"].values())
    okura_rooms = okura["room_snapshot"]["rooms"]
    assert len(okura_rooms) == 8
    assert {room["size_sqm"] for room in okura_rooms} == {44, 56, 75, 82, 228}
    assert {room["name_ja"] for room in okura_rooms} >= {"プレステージルーム", "ロイヤルスイート"}
    assert "合計 15%" in okura["service_charge_note_zh"]
    assert "service_charge_note_" in html
    shangrila = by_id["shangrila_taipei"]
    assert shangrila["verified_at"] == "2026-12-14"
    assert "43 樓泳池開放至 15:00" in shangrila["facility_notes"]["zh"]
    assert "closes at 20:00" in shangrila["lounge"]["access_en"]
    assert shangrila["service_charge_source_url"] in shangrila["source_urls"]
    assert "10%" in shangrila["service_charge_note_en"]
    assert shangrila.get("service_charge_percent") is None
    assert shangrila["room_inventory"] == 420
    assert len(shangrila["restaurants"]) == 8
    assert shangrila["lounge"]["name"] == "Horizon Club Lounge"
    assert shangrila["lounge"]["location"] == "Level 36"
    assert shangrila["lounge"]["source_type"] == "official"
    assert shangrila["lounge"]["observed_at"] == "2026-11-20"
    assert "17:30–19:30" in shangrila["lounge"]["benefits_zh"]
    assert "43 樓" in shangrila["facility_notes"]["zh"]
    assert shangrila["room_snapshot"]["observed_at"] == "2026-11-20"
    assert "420 間" in shangrila["room_snapshot"]["count_note_zh"]
    assert "37 間" not in shangrila["room_snapshot"]["count_note_zh"]
    shangrila_rooms = shangrila["room_snapshot"]["rooms"]
    assert len(shangrila_rooms) == 14
    assert min(room["size_sqm"] for room in shangrila_rooms) == 36
    assert max(room["size_sqm"] for room in shangrila_rooms) == 226
    assert next(room for room in shangrila_rooms if room["name_en"] == "Horizon Premier Room")["size_sqm"] == 58
    assert next(room for room in shangrila_rooms if room["name_en"] == "Horizon Superior Room")["size_sqm"] == 36
    assert next(room for room in shangrila_rooms if room["name_en"] == "Superior Room")["name_ja"] == "スーペリアルーム"
    assert next(room for room in shangrila_rooms if room["name_en"] == "Two Deluxe Rooms Inter-Connecting")["size_sqm"] == 80
    mayfull = by_id["grand_mayfull_taipei"]
    assert mayfull["room_inventory"] == 146
    mayfull_inventory = mayfull["room_snapshot"]["inventory_by_category"]
    assert mayfull_inventory["source_type"] == "official"
    assert mayfull_inventory["source_url"] == "https://www.grandmayfull.com/public/room"
    assert mayfull_inventory["source_url"] in mayfull["source_urls"]
    assert [(row["name_en"], row["room_count"]) for row in mayfull_inventory["categories"]] == [("Suites", 20)]
    assert all("room_count" not in row for row in mayfull["room_snapshot"]["rooms"])
    assert by_id["grand_mayfull_taipei"]["lounge"]["kind"] == "members_club"
    mayfull_rooms = by_id["grand_mayfull_taipei"]["room_snapshot"]["rooms"]
    assert len(mayfull_rooms) == 9
    assert min(room["size_sqm"] for room in mayfull_rooms) == 50
    assert max(room["size_sqm"] for room in mayfull_rooms) == 250
    assert by_id["grand_mayfull_taipei"]["service_charge_percent"] == 10
    assert by_id["grand_mayfull_taipei"]["service_charge_source_type"] == "official"
    assert "5% 稅" in mayfull["service_charge_note_zh"]
    assert mayfull["lounge"]["source_url"] == "https://www.grandmayfull.com/public/club9"
    assert "members" in mayfull["lounge"]["access_en"]
    steam_room = mayfull["facilities_evidence"]["steam_room"]
    assert steam_room["source_url"] == "https://www.grandmayfull.com/public/facilities"
    assert steam_room["observed_at"] == mayfull["verified_at"]
    assert by_id["grand_hyatt_taipei"]["room_inventory"] == 850
    assert len(by_id["grand_hyatt_taipei"]["restaurants"]) == 8
    assert by_id["grand_hyatt_taipei"]["verified_at"] == "2026-11-20"
    hyatt_profile = by_id["grand_hyatt_taipei"]
    hyatt_stay = hyatt_profile["stay_times"]
    assert (hyatt_stay["check_in"], hyatt_stay["check_out"]) == ("15:00", "12:00")
    assert hyatt_stay["source_type"] == "official"
    assert hyatt_stay["source_url"] == (
        "https://www.hyatt.com/grand-hyatt/en-US/taigh-grand-hyatt-taipei/faqs"
    )
    assert hyatt_stay["source_url"] in hyatt_profile["source_urls"]
    assert hyatt_stay["observed_at"] == "2026-12-03"
    assert "18 or older" in hyatt_stay["notes"]["en"]
    assert "roll-in showers" in hyatt_stay["notes"]["en"]
    assert "空房情況" in hyatt_stay["notes"]["zh"]
    assert "when checking in" in hyatt_stay["notes"]["en"]
    assert "繁忙期" in hyatt_stay["notes"]["ja"]
    assert by_id["grand_hyatt_taipei"]["lounge"]["name"] == "Grand Club Lounge"
    assert by_id["grand_hyatt_taipei"]["lounge"]["hours"] == "07:00–21:00"
    assert by_id["grand_hyatt_taipei"]["lounge"]["source_type"] == "official"
    assert by_id["grand_hyatt_taipei"]["lounge"]["observed_at"] == "2026-11-20"
    assert "16 歲以上" in by_id["grand_hyatt_taipei"]["facility_notes"]["zh"]
    grand_hyatt_rooms = by_id["grand_hyatt_taipei"]["room_snapshot"]["rooms"]
    assert by_id["grand_hyatt_taipei"]["room_snapshot"]["source_type"] == "official"
    assert by_id["grand_hyatt_taipei"]["room_snapshot"]["observed_at"] == "2026-11-20"
    assert len(grand_hyatt_rooms) == 22
    assert min(room.get("size_sqm_min", room.get("size_sqm")) for room in grand_hyatt_rooms) == 33
    assert max(room.get("size_sqm_max", room.get("size_sqm")) for room in grand_hyatt_rooms) == 221
    hyatt_101_king = next(room for room in grand_hyatt_rooms if room["name_en"] == "1 King Bed 101 View")
    assert (hyatt_101_king["size_sqm_min"], hyatt_101_king["size_sqm_max"]) == (33, 40)
    assert next(room for room in grand_hyatt_rooms if room["name_en"] == "Diplomat Suite")["size_sqm"] == 188
    assert {room["name_zh"] for room in grand_hyatt_rooms} >= {"總裁套房", "總統套房"}
    assert "service_charge_percent" not in by_id["grand_hyatt_taipei"]
    assert by_id["grand_hyatt_taipei"]["service_charge_source_type"] == "event_organizer"
    assert by_id["grand_hyatt_taipei"]["service_charge_source_url"] == "https://www.topbs.org.tw/ehc-topbs/s/w/year_hotel/article/e7cacbc57feb4cdcafe49158266c8c4a"
    assert all(
        "15.5%" in by_id["grand_hyatt_taipei"][f"service_charge_note_{language}"]
        for language in ("zh", "en", "ja")
    )
    assert by_id["w_taipei"]["room_inventory"] == 405
    assert len(by_id["w_taipei"]["restaurants"]) == 4
    w_taipei = by_id["w_taipei"]
    spa_guide = "https://www.marriott.com/marriottassets/marriott/TPEWH/PDF/TPEWH_Away_Spa_Menu_English.pdf#page=2"
    for facility in ("sauna", "steam_room"):
        assert w_taipei["facilities"][facility] is True
        assert w_taipei["facilities_evidence"][facility] == {
            "source_type": "official",
            "source_url": spa_guide,
            "observed_at": "2026-12-01",
        }
    assert spa_guide in w_taipei["source_urls"]
    assert "before and after spa treatments" in w_taipei["facility_notes"]["en"]
    assert by_id["w_taipei"]["verified_at"] == "2026-11-12"
    assert by_id["w_taipei"]["lounge"] == {
        "available": True,
        "name": "WOOBAR",
        "kind": "bar_lounge",
    }
    yen = next(
        restaurant
        for restaurant in by_id["w_taipei"]["restaurants"]
        if restaurant["name"] == "YEN Chinese Restaurant"
    )
    assert yen["status"] == "temporarily_closed"
    assert yen["expected_reopening"] == "2027-06"
    w_rooms = by_id["w_taipei"]["room_snapshot"]["rooms"]
    assert by_id["w_taipei"]["room_snapshot"]["source_type"] == "ota"
    assert by_id["w_taipei"]["room_snapshot"]["observed_at"] == "2026-11-12"
    assert len(w_rooms) == 12
    assert sum(bool(room.get("category_only")) for room in w_rooms) == 2
    assert min(room["size_sqm"] for room in w_rooms) == 43
    assert max(room["size_sqm"] for room in w_rooms) == 365
    assert {room["name_zh"] for room in w_rooms} >= {"奇妙客房", "壯美客房", "絕佳客房", "酷角客房", "頂級驚喜套房"}
    assert {room["name_ja"] for room in w_rooms} >= {
        "ワンダフルルーム",
        "スペクタキュラールーム",
        "ファビュラスルーム",
        "クールコーナールーム",
        "マーヴェラススイート",
        "WOWスイート",
        "エクストリームWOWスイート",
    }
    assert next(room for room in w_rooms if room["name_en"] == "WOW Suite")["size_sqm"] == 116
    assert "service_charge_percent" not in by_id["w_taipei"]
    regent = by_id["regent_taipei"]
    regent_rooms = regent["room_snapshot"]["rooms"]
    assert regent["verified_at"] == "2026-11-17"
    assert regent["stay_times"]["observed_at"] == "2026-12-03"
    assert "無障礙客房" in regent["stay_times"]["notes"]["zh"]
    assert "first-come, first-served" in regent["stay_times"]["notes"]["en"]
    assert "バリアフリー客室" in regent["stay_times"]["notes"]["ja"]
    assert regent["stay_times"]["source_url"].endswith("/news/faq")
    assert regent["room_snapshot"]["source_type"] == "official"
    assert regent["room_snapshot"]["observed_at"] == "2026-11-17"
    assert len(regent_rooms) == 11
    assert min(room["size_sqm"] for room in regent_rooms) == 39
    assert max(room["size_sqm"] for room in regent_rooms) == 210
    assert {room["name_zh"] for room in regent_rooms} >= {"精緻客房", "雲天露臺家庭房", "大班豪華客房", "總統套房"}
    assert next(room for room in regent_rooms if room["name_en"] == "Corner Suite")["size_sqm"] == 110
    regent_ja = {room["name_en"]: room["name_ja"] for room in regent_rooms}
    assert regent_ja["Superior Room"] == "スペリアルーム"
    assert regent_ja["Deluxe Room"] == "デラックス ルーム"
    assert regent_ja["Premier Room"] == "プレミアルーム"
    assert regent_ja["Balcony Room"] == "バルコニールーム"
    assert regent_ja["Tai Pan Room"] == "タイパンルーム"
    assert "service_charge_percent" not in regent
    assert "合計 15.5%" in regent["service_charge_note_zh"]
    assert by_id["eslite_hotel"]["room_inventory"] == 104
    assert len(by_id["eslite_hotel"]["restaurants"]) == 3
    assert by_id["eslite_hotel"]["facilities"]["fitness"] is True
    assert by_id["eslite_hotel"]["facilities"]["pool"] is None
    assert by_id["eslite_hotel"]["verified_at"] == "2026-12-14"
    eslite = by_id["eslite_hotel"]
    assert eslite["lounge"]["kind"] == "lobby_lounge"
    assert eslite["lounge"]["source_url"].endswith("/restaurant/the-lounge/")
    assert eslite["facilities_evidence"]["fitness"]["source_url"] == "https://www.eslitehotel.com/jp/"
    eslite_dining = {venue["name"]: venue for venue in eslite["restaurants"]}
    assert all(venue["source_type"] == "official" and venue["source_url"] in eslite["source_urls"]
               for venue in eslite_dining.values())
    assert "closed Mondays" in eslite_dining["In Between"]["type_en"]
    assert "06:00–22:00" in by_id["eslite_hotel"]["facility_notes"]["zh"]
    assert by_id["eslite_hotel"]["lounge"] == {
        "available": True,
        "name": "The Lounge",
        "kind": "lobby_lounge",
        "source_type": "official",
        "source_url": "https://www.eslitehotel.com/restaurant/the-lounge/",
        "observed_at": "2026-12-14",
    }
    eslite_rooms = by_id["eslite_hotel"]["room_snapshot"]["rooms"]
    assert len(eslite_rooms) == 5
    assert eslite_rooms[-1]["size_sqm_min"] == 89
    assert eslite_rooms[-1]["size_sqm_max"] == 182
    assert sum(room["room_count"] for room in eslite_rooms) == 104
    assert {room["name_ja"] for room in eslite_rooms} >= {
        "デラックスルーム",
        "スタジオルーム",
        "スイートルーム",
        "ライブラリールーム",
    }
    assert '<script src="./assets/js/hotel-room-counts.js"></script>' in html
    room_count_js = Path("public/assets/js/hotel-room-counts.js").read_text(encoding="utf-8")
    assert 'zh: "官方房數"' in room_count_js
    assert "room.room_count" in room_count_js
    assert 'cell.textContent = Number.isInteger(count)' in room_count_js
    assert "room.size_sqm_min??room.size_sqm" in html
    assert "room.sizeMax!==room.sizeMin" in html
    assert "≈${area}</a>" in html
    assert "function rateRoomLabel(row)" in html
    assert "['愛心房','Accessible']" in html
    metropolitan = by_id["hotel_metropolitan_premier_taipei"]
    assert metropolitan["verified_at"] == "2026-11-20"
    assert metropolitan["room_inventory"] == 288
    assert metropolitan["service_charge_percent"] == 10
    assert metropolitan["service_charge_source_type"] == "official"
    assert metropolitan["service_charge_source_url"].endswith("/stay/plan/flexible.html")
    assert any("shukuhakuyakkan_en2025.pdf" in url for url in metropolitan["source_urls"])
    assert len(metropolitan["restaurants"]) == 7
    assert metropolitan["facilities"] == {"pool": True, "fitness": True, "spa": True, "sauna": True, "steam_room": True}
    assert "室內恆溫游泳池" in metropolitan["facility_notes"]["zh"]
    assert "4 間餐廳、2 間酒吧及 1 間烘焙坊" in metropolitan["facility_notes"]["zh"]
    assert metropolitan["lounge"]["kind"] == "executive_club"
    assert metropolitan["lounge"]["hours"] == "10:00-22:00"
    assert metropolitan["lounge"]["source_type"] == "official"
    assert metropolitan["lounge"]["observed_at"] == "2026-12-02"
    lounge = metropolitan["lounge"]
    assert lounge["source_url"].endswith("/WelcomeletterCN.pdf#page=1")
    assert lounge["source_url"] in metropolitan["source_urls"]
    for lang in ("zh", "en", "ja"):
        assert all(term in lounge[f"access_{lang}"] for term in ("14:00", "13:00", "NT$1,200", "NT$600"))
    assert metropolitan["facilities_evidence"].keys() == metropolitan["facilities"].keys()
    for evidence in metropolitan["facilities_evidence"].values():
        assert evidence["source_type"] == "official"
        assert evidence["source_url"] in metropolitan["source_urls"]
        assert evidence["observed_at"] == "2026-12-02"
    assert metropolitan["facilities_evidence"]["pool"]["source_url"].endswith("/spa/pool.html")
    assert metropolitan["facilities_evidence"]["sauna"]["source_url"].endswith("/spa/pool.html")
    assert metropolitan["facilities_evidence"]["fitness"]["source_url"].endswith("/spa/Fitness.html")
    for note in metropolitan["facility_notes"].values():
        assert all(term in note for term in ("06:30", "22:30", "12:30", "13:30", "18:00", "18:30", "15:30", "17"))
    assert metropolitan["stay_times"]["observed_at"] == "2026-11-20"
    assert metropolitan["room_snapshot"]["observed_at"] == "2026-11-20"
    assert "288 間" in metropolitan["room_snapshot"]["count_note_zh"]
    jr_inventory = metropolitan["room_snapshot"]["inventory_by_category"]
    assert jr_inventory["source_type"] == "official"
    assert jr_inventory["source_url"] == "https://www.jreast.co.jp/tc/pdf/press_20210825_tc.pdf#page=4"
    assert jr_inventory["source_url"] in metropolitan["source_urls"]
    assert jr_inventory["published_at"] == "2021-08-19"
    assert [row["room_count"] for row in jr_inventory["categories"]] == [192, 54, 11, 31]
    assert sum(row["room_count"] for row in jr_inventory["categories"]) == metropolitan["room_inventory"] == 288
    jr_rooms = metropolitan["room_snapshot"]["rooms"]
    assert all("room_count" not in row for row in jr_rooms)
    assert len(jr_rooms) == 21
    assert min(room.get("size_sqm_min", room.get("size_sqm")) for room in jr_rooms) == 36
    assert max(room.get("size_sqm_max", room.get("size_sqm")) for room in jr_rooms) == 210
    assert by_id["solaria_nishitetsu_taipei"]["room_inventory"] == 298
    assert len(by_id["solaria_nishitetsu_taipei"]["restaurants"]) == 1
    assert by_id["solaria_nishitetsu_taipei"]["facilities"]["fitness"] is True
    assert by_id["solaria_nishitetsu_taipei"]["facilities"]["pool"] is None
    assert by_id["solaria_nishitetsu_taipei"]["verified_at"] == "2026-11-21"
    solaria = by_id["solaria_nishitetsu_taipei"]
    solaria_stay = solaria["stay_times"]
    assert (solaria_stay["check_in"], solaria_stay["check_out"]) == ("15:00", "11:00")
    assert solaria_stay["source_type"] == "official"
    assert solaria_stay["source_url"] == "https://solaria-taipei.nnr-h.com/"
    assert solaria_stay["source_url"] in solaria["source_urls"]
    assert solaria_stay["observed_at"] == "2026-12-02"
    for note in solaria_stay["notes"].values():
        assert all(value in note for value in ("12:00", "14:00", "500"))
    assert solaria["facilities_evidence"]["fitness"]["source_url"] == "https://solaria-taipei.nnr-h.com/stay/premium-room"
    assert "24 hours" in solaria["facility_notes"]["en"]
    assert "https://solaria-taipei.nnr-h.com/stay/compact-queen" in solaria["source_urls"]
    for note in solaria["facility_notes"].values():
        assert "15" in note and "13" in note
    assert "The Compact Queen cannot accommodate a crib." in solaria["facility_notes"]["en"]
    assert (
        by_id["solaria_nishitetsu_taipei"]["room_snapshot"]["observed_at"]
        == "2026-09-23"
    )
    solaria_rooms = by_id["solaria_nishitetsu_taipei"]["room_snapshot"]["rooms"]
    assert len(solaria_rooms) == 15
    assert min(room["size_sqm"] for room in solaria_rooms) == 18
    assert max(room["size_sqm"] for room in solaria_rooms) == 39
    assert {room["name_ja"] for room in solaria_rooms} >= {"コンパクトクイーン", "プレミアムルーム"}
    assert by_id["regent_taipei"]["room_inventory"] == 538
    regent_snapshot = by_id["regent_taipei"]["room_snapshot"]
    inventory = regent_snapshot["inventory_by_category"]
    assert inventory["source_type"] == "official"
    assert inventory["source_url"] == "https://www.regenttaiwan.com/about/"
    assert inventory["source_url"] in by_id["regent_taipei"]["source_urls"]
    counts = {row["name_en"]: row["room_count"] for row in inventory["categories"]}
    assert counts == {"Guest Rooms": 478, "Suites": 60}
    assert sum(counts.values()) == by_id["regent_taipei"]["room_inventory"]
    assert all("room_count" not in row for row in regent_snapshot["rooms"])
    assert len(by_id["regent_taipei"]["restaurants"]) == 8
    assert by_id["regent_taipei"]["facilities"]["sauna"] is True
    assert regent["facilities"]["steam_room"] is True
    assert regent["facilities_evidence"]["steam_room"] == {
        "source_type": "official",
        "source_url": "https://www.regenttaiwan.com/wellness",
        "observed_at": "2026-12-02",
    }
    assert regent["facilities_evidence"]["steam_room"]["source_url"] in regent["source_urls"]
    assert by_id["regent_taipei"]["lounge"]["name"] == "Tai Pan Lounge"
    assert by_id["regent_taipei"]["lounge"]["kind"] == "executive_lounge"
    assert by_id["regent_taipei"]["lounge"]["source_type"] == "official"
    assert "2026 年 9 月 24 日至 11 月 30 日" in by_id["regent_taipei"]["facility_notes"]["zh"]
    assert "三溫暖區設有蒸氣室" in regent["facility_notes"]["zh"]
    assert by_id["taipei_marriott"]["room_inventory"] == 318
    assert any("taiwanstay.net.tw" in url for url in by_id["taipei_marriott"]["source_urls"])
    assert len(by_id["taipei_marriott"]["restaurants"]) == 6
    assert by_id["taipei_marriott"]["verified_at"] == "2026-11-21"
    assert by_id["taipei_marriott"]["facilities"]["sauna"] is True
    assert by_id["taipei_marriott"]["facilities"]["steam_room"] is None
    assert "維持待核實" in by_id["taipei_marriott"]["facility_notes"]["zh"]
    assert by_id["taipei_marriott"]["lounge"]["name"] == "Executive Lounge"
    assert by_id["taipei_marriott"]["lounge"]["source_type"] == "official"
    assert by_id["taipei_marriott"]["lounge"]["observed_at"] == "2026-11-21"
    assert "Platinum" in by_id["taipei_marriott"]["lounge"]["access_en"]
    marriott = by_id["taipei_marriott"]
    schedule = marriott["lounge"]["service_schedule_evidence"]
    assert schedule["source_type"] == "official"
    assert schedule["source_url"] in marriott["source_urls"]
    assert all("17:30" in marriott["lounge"][f"access_{lang}"] for lang in ("zh", "en", "ja"))
    assert schedule["source_url"].endswith("cat=page&id=37")
    assert all("07:00" in marriott["lounge"][f"access_{lang}"] for lang in ("zh", "en", "ja"))
    for field, source_id in {"pool": 36, "fitness": 34, "spa": 66, "sauna": 34}.items():
        evidence = marriott["facilities_evidence"][field]
        assert evidence["source_type"] == "official"
        assert evidence["source_url"].endswith(f"cat=page&id={source_id}")
        assert evidence["source_url"] in marriott["source_urls"]
    assert "steam_room" not in marriott["facilities_evidence"]
    assert all("130" in note for note in marriott["facility_notes"].values())
    assert marriott["service_charge_percent"] == 10
    assert marriott["service_charge_source_type"] == "official"
    assert marriott["service_charge_source_url"].endswith("cat=page&id=14")
    assert "Privilege Room" in marriott["service_charge_note_en"]
    snapshot = by_id["taipei_marriott"]["room_snapshot"]
    assert snapshot["observed_at"] == "2026-11-21"
    assert snapshot["source_type"] == "official"
    assert len(snapshot["rooms"]) == 7
    assert {room["name_en"] for room in snapshot["rooms"]} >= {"Classic Room", "Brilliant Suite"}
    assert {room["size_sqm"] for room in snapshot["rooms"]} >= {40, 51, 65, 80}
    palais = by_id["palais_de_chine"]
    assert palais["verified_at"] == "2026-11-20"
    assert palais["room_inventory"] == 277
    assert palais["service_charge_percent"] == 10
    assert palais["service_charge_source_type"] == "official"
    assert "31/31/262" in palais["service_charge_source_url"]
    assert any("media.taiwan.net.tw" in url for url in palais["source_urls"])
    assert any("preferredhotels.com" in url for url in palais["source_urls"])
    assert len(palais["restaurants"]) == 3
    assert palais["facilities"] == {"pool": None, "fitness": True, "spa": None, "sauna": None, "steam_room": None}
    assert "06:30–23:00" in palais["facility_notes"]["zh"]
    assert "remain pending" in palais["facility_notes"]["en"]
    assert palais["lounge"]["name"] == "Le Salon VIP Lounge"
    assert palais["lounge"]["source_type"] == "official"
    assert "complimentary light snacks and beverages" in palais["lounge"]["access"]
    assert palais["room_snapshot"]["source_type"] == "official"
    assert palais["room_snapshot"]["observed_at"] == "2026-11-20"
    assert len(palais["room_snapshot"]["rooms"]) == 9
    assert {room["size_sqm"] for room in palais["room_snapshot"]["rooms"]} == {30, 37, 50, 67}
    royal_nikko = by_id["royal_nikko_taipei"]
    assert royal_nikko["room_inventory"] == 202
    assert len(royal_nikko["restaurants"]) == 5
    assert royal_nikko["facilities"] == {"pool": True, "fitness": True, "spa": True, "sauna": True, "steam_room": None}
    assert royal_nikko["lounge"]["name"] == "Royal VIP Lounge"
    assert royal_nikko["room_snapshot"]["source_type"] == "official"
    assert royal_nikko["room_snapshot"]["observed_at"] == "2026-11-20"
    assert len(royal_nikko["room_snapshot"]["rooms"]) == 7
    assert any(room["name_zh"] == "景隅套房" for room in royal_nikko["room_snapshot"]["rooms"])
    assert {room["name_ja"] for room in royal_nikko["room_snapshot"]["rooms"]} >= {"スーペリアルーム", "ロイヤルスイート"}
    assert {room["size_sqm"] for room in royal_nikko["room_snapshot"]["rooms"]} == {26, 32, 38, 50, 65, 89, 125}
    le_meridien = by_id["le_meridien_taipei"]
    assert le_meridien["verified_at"] == "2026-11-20"
    assert le_meridien["room_inventory"] == 160
    assert "check-in age of 20" in le_meridien["stay_times"]["notes"]["en"]
    assert "accessible parking" in le_meridien["stay_times"]["notes"]["en"]
    assert le_meridien["service_charge_percent"] is None
    assert "住宿服務費維持待核實" in le_meridien["service_charge_note_zh"]
    assert len(le_meridien["restaurants"]) == 4
    assert le_meridien["facilities"] == {"pool": True, "fitness": True, "spa": False, "sauna": True, "steam_room": True}
    steam_evidence = le_meridien["facilities_evidence"]["steam_room"]
    assert steam_evidence["source_type"] == "dated_media"
    assert steam_evidence["source_checked_at"] == "2026-11-13"
    assert steam_evidence["source_url"] in le_meridien["source_urls"]
    assert all("22:30" in note for note in le_meridien["facility_notes"].values())
    assert "室內溫水游泳池" in le_meridien["facility_notes"]["zh"]
    assert "06:00–22:30" in le_meridien["facility_notes"]["zh"]
    assert le_meridien["lounge"]["name"] == "Le Méridien Club Lounge"
    assert le_meridien["lounge"]["source_type"] == "official"
    assert le_meridien["lounge"]["observed_at"] == "2026-11-20"
    assert "白金卡、鈦金卡及大使會員" in le_meridien["lounge"]["access_zh"]
    assert "不推定" in le_meridien["lounge"]["benefits_zh"]
    assert le_meridien["room_snapshot"]["source_type"] == "official"
    assert le_meridien["room_snapshot"]["observed_at"] == "2026-10-08"
    assert "160 間" in le_meridien["room_snapshot"]["count_note_zh"]
    assert len(le_meridien["room_snapshot"]["rooms"]) == 11
    assert {room["size_sqm"] for room in le_meridien["room_snapshot"]["rooms"]} == {38, 60, 75, 157, 223}
    assert "serviceChargeInfo" in html
    assert "Number.isFinite(charge)&&charge>0" in html
    assert "Number.isFinite(charge)&&charge>=0" not in html
    assert "rawStated==null?NaN:Number(rawStated)" in html
    assert 'data-i18n="serviceCharge"' in html
    assert "service_charge_percent" in html
    assert "observedMatch.name=roomLabel(room)" in html
    hoshinoya = by_id["hoshinoya_guguan"]
    assert hoshinoya["room_inventory"] == 49
    inventory = hoshinoya["room_inventory_evidence"]
    assert inventory["source_type"] == "official"
    assert inventory["source_url"].endswith("/12/2026/224374/")
    assert inventory["source_url"] in hoshinoya["source_urls"]
    assert all("49" in text for text in hoshinoya["facility_notes"].values())
    transport = hoshinoya["stay_times"]["transport_evidence"]
    assert transport["source_url"].endswith("/access/")
    assert transport["source_url"] in hoshinoya["source_urls"]
    assert all("15–20" in text or "15〜20" in text for text in hoshinoya["stay_times"]["notes"].values())
    assert "occupancy limit" in hoshinoya["stay_times"]["notes"]["en"]
    assert hoshinoya["service_charge_percent"] == 10
    assert len(hoshinoya["restaurants"]) == 2
    assert hoshinoya["facilities"] == {
        "pool": True,
        "fitness": None,
        "spa": True,
        "sauna": True,
        "steam_room": None,
    }
    lounge = hoshinoya["lounge"]
    assert lounge["available"] is True
    assert lounge["kind"] == "guest_lounge"
    assert lounge["source_type"] == "official"
    assert lounge["source_url"] in hoshinoya["source_urls"]
    assert "hours" in lounge["access_en"].lower()
    assert set(hoshinoya["facilities_evidence"]) == {"pool", "spa", "sauna"}
    for evidence in hoshinoya["facilities_evidence"].values():
        assert evidence["source_type"] == "official"
        assert evidence["source_url"] in hoshinoya["source_urls"]
    assert "regular sauna hours remain unverified" in hoshinoya["facility_notes"]["en"]
    assert hoshinoya["room_snapshot"]["source_type"] == "official"
    assert [room["name_zh"] for room in hoshinoya["room_snapshot"]["rooms"]] == [
        "水明",
        "風音",
        "月見",
        "山霞",
        "森羅",
    ]
    assert {room["size_sqm"] for room in hoshinoya["room_snapshot"]["rooms"]} == {
        75,
        87,
        105,
        112,
        216,
    }
    windsor = by_id["windsor_taichung"]
    assert windsor["room_inventory"] == 149
    assert windsor["service_charge_percent"] is None
    assert windsor["service_charge_source_type"] == "pending"
    assert windsor["service_charge_source_url"] in windsor["source_urls"]
    assert "credit-card stay offers" in windsor["service_charge_note_en"]
    assert set(windsor["facilities_evidence"]) == {"pool", "fitness", "sauna", "steam_room"}
    for facility in windsor["facilities_evidence"].values():
        assert facility["source_type"] == "official"
        assert facility["source_url"] in windsor["source_urls"]
    for lang in ("zh", "en", "ja"):
        assert all(time in windsor["facility_notes"][lang] for time in ("06:00", "23:00", "22:40"))
    assert "原定 12 月 7 日的全區例行保養移至 11 月 30 日" in windsor["facility_notes"]["zh"]
    assert "Only the pool is closed December 1–4" in windsor["facility_notes"]["en"]
    assert "https://www.neu.org.tw/article/6/9" in windsor["source_urls"]
    assert len(windsor["restaurants"]) == 5
    assert windsor["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": True,
        "sauna": True,
        "steam_room": True,
    }
    assert windsor["lounge"] == {"available": False, "name": None, "kind": "none"}
    assert windsor["room_snapshot"]["source_type"] == "official"
    assert len(windsor["room_snapshot"]["rooms"]) == 10
    assert {room["name_en"] for room in windsor["room_snapshot"]["rooms"]} >= {
        "Superior King Bed Room",
        "Windsor Suite",
    }
    assert min(room["size_sqm"] for room in windsor["room_snapshot"]["rooms"]) == 31
    assert max(room["size_sqm"] for room in windsor["room_snapshot"]["rooms"]) == 165
    intercontinental_taichung = by_id["intercontinental_taichung"]
    assert intercontinental_taichung["room_inventory"] == 206
    assert intercontinental_taichung.get("service_charge_percent") is None
    assert intercontinental_taichung["service_charge_source_type"] == "pending"
    fee_source = intercontinental_taichung["service_charge_source_url"]
    assert fee_source.endswith("/promotion/timeless-ride/")
    assert fee_source in intercontinental_taichung["source_urls"]
    assert all("15.5%" in intercontinental_taichung[f"service_charge_note_{lang}"] for lang in ("zh", "en", "ja"))
    club = intercontinental_taichung["lounge"]
    assert club["eligibility_evidence"]["source_url"] == "https://taichungic.com/facilities/"
    assert "Royal Ambassadors" in club["access_en"]
    assert "advance reservation" in club["access_en"]
    assert "service_charge_percent" not in intercontinental_taichung
    stay = intercontinental_taichung["stay_times"]
    assert (stay["check_in"], stay["check_out"]) == ("15:00", "12:00")
    assert stay["source_type"] == "official"
    assert stay["source_url"] in intercontinental_taichung["source_urls"]
    assert "check-in age is 18" in stay["notes"]["en"]
    assert "two accessible rooms" in stay["notes"]["en"]
    assert "11 wheelchair-accessible parking spaces" in stay["notes"]["en"]
    assert len(intercontinental_taichung["restaurants"]) == 5
    assert intercontinental_taichung["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": None,
        "sauna": True,
        "steam_room": True,
    }
    assert {key: intercontinental_taichung["lounge"][key] for key in ('available', 'name', 'kind')} == {
        "available": True,
        "name": "洲際行政俱樂部",
        "kind": "executive_lounge",
    }
    assert intercontinental_taichung["lounge"]["source_type"] == "official"
    assert intercontinental_taichung["lounge"]["source_url"].endswith("/facilities/club-lounge/")
    assert all("17:30" in intercontinental_taichung["lounge"][f"access_{lang}"] for lang in ("zh", "en", "ja"))
    evidence = intercontinental_taichung["facilities_evidence"]
    for facility in ("pool", "sauna", "steam_room"):
        assert evidence[facility]["source_type"] == "official"
        assert evidence[facility]["source_url"] == "https://taichungic.com/facilities/outdoor-swimming-pool/"
    assert evidence["fitness"]["source_type"] == "official"
    assert evidence["fitness"]["source_url"] == "https://taichungic.com/facilities/health-club/"
    assert all("16" in intercontinental_taichung["facility_notes"][language] for language in ("zh", "en", "ja"))
    assert "20:00" in intercontinental_taichung["facility_notes"]["en"]
    assert intercontinental_taichung["facilities"]["spa"] is None
    assert intercontinental_taichung["room_snapshot"]["source_type"] == "official"
    assert len(intercontinental_taichung["room_snapshot"]["rooms"]) == 6
    assert {room["name_en"] for room in intercontinental_taichung["room_snapshot"]["rooms"]} == {
        "Classic Room",
        "Premium Room",
        "Midtown Suite",
        "Vista Suite",
        "Royal Suite",
        "Presidential Suite",
    }
    assert min(room["size_sqm"] for room in intercontinental_taichung["room_snapshot"]["rooms"]) == 40
    assert max(room["size_sqm"] for room in intercontinental_taichung["room_snapshot"]["rooms"]) == 173
    grand_hilai_kaohsiung = by_id["grand_hilai_kaohsiung"]
    assert grand_hilai_kaohsiung["room_inventory"] == 540
    assert grand_hilai_kaohsiung["service_charge_percent"] == 10
    assert grand_hilai_kaohsiung["service_charge_source_type"] == "official"
    assert grand_hilai_kaohsiung["service_charge_source_url"] == (
        "https://www.grand-hilai.com/room-detail/superior-room/"
    )
    assert grand_hilai_kaohsiung["service_charge_source_url"] in grand_hilai_kaohsiung["source_urls"]
    assert all("10%" in grand_hilai_kaohsiung[f"service_charge_note_{lang}"] for lang in ("zh", "en", "ja"))
    assert len(grand_hilai_kaohsiung["restaurants"]) == 13
    assert grand_hilai_kaohsiung["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": False,
        "sauna": True,
        "steam_room": True,
    }
    facilities = grand_hilai_kaohsiung["facilities_evidence"]
    assert facilities["pool"]["source_url"].endswith("/fac-detail/swimming-pool/")
    assert facilities["steam_room"]["source_url"].endswith("/fac-detail/sauna/")
    assert "December 7 and 21, 2026" in grand_hilai_kaohsiung["facility_notes"]["en"]
    assert grand_hilai_kaohsiung["lounge"] == {
        "available": True,
        "name": "商務貴賓軒",
        "kind": "executive_lounge",
    }
    assert grand_hilai_kaohsiung["room_snapshot"]["source_type"] == "official"
    assert len(grand_hilai_kaohsiung["room_snapshot"]["rooms"]) == 29
    assert {room["name_en"] for room in grand_hilai_kaohsiung["room_snapshot"]["rooms"]} >= {
        "Superior Room",
        "Presidential Suite",
        "Hello Kitty Parisian Chic Premium Family Room",
    }
    assert min(room["size_sqm"] for room in grand_hilai_kaohsiung["room_snapshot"]["rooms"]) == 33
    assert max(room["size_sqm"] for room in grand_hilai_kaohsiung["room_snapshot"]["rooms"]) == 510
    intercontinental_kaohsiung = by_id["intercontinental_kaohsiung"]
    assert intercontinental_kaohsiung["room_inventory"] == 253
    assert "service_charge_percent" not in intercontinental_kaohsiung
    assert len(intercontinental_kaohsiung["restaurants"]) == 6
    assert intercontinental_kaohsiung["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": None,
        "sauna": True,
        "steam_room": True,
    }
    kaohsiung_facilities = intercontinental_kaohsiung["facilities_evidence"]
    pool_url = "https://ickaohsiung.com/facilities/swimmingpool/"
    gym_url = "https://ickaohsiung.com/facilities/gym/"
    for facility in ("pool", "steam_room", "sauna"):
        assert kaohsiung_facilities[facility]["source_type"] == "official"
        assert kaohsiung_facilities[facility]["source_url"] == pool_url
    assert kaohsiung_facilities["fitness"]["source_url"] == gym_url
    assert pool_url in intercontinental_kaohsiung["source_urls"]
    assert gym_url in intercontinental_kaohsiung["source_urls"]
    for language in ("zh", "en", "ja"):
        assert "130" in intercontinental_kaohsiung["facility_notes"][language]
        assert "18" in intercontinental_kaohsiung["stay_times"]["notes"][language]
    kaohsiung_club = intercontinental_kaohsiung["lounge"]
    assert kaohsiung_club["available"] is True
    assert kaohsiung_club["name"] == "洲際行政俱樂部"
    assert kaohsiung_club["kind"] == "executive_lounge"
    assert kaohsiung_club["source_type"] == "official"
    assert kaohsiung_club["source_url"] == "https://ickaohsiung.com/facilities/club/"
    assert kaohsiung_club["source_url"] in intercontinental_kaohsiung["source_urls"]
    assert "two garments per stay" in kaohsiung_club["access_en"]
    assert "Guests who book suites directly also receive" in kaohsiung_club["access_en"]
    assert "three accessible rooms" in intercontinental_kaohsiung["stay_times"]["notes"]["en"]
    assert "https://ickaohsiung.com/about/content/" in intercontinental_kaohsiung["source_urls"]
    assert all("17:30" in kaohsiung_club[f"access_{lang}"] for lang in ("zh", "en", "ja"))
    assert "Royal Ambassadors" in kaohsiung_club["access_en"]
    assert intercontinental_kaohsiung["room_snapshot"]["source_type"] == "official"
    assert len(intercontinental_kaohsiung["room_snapshot"]["rooms"]) == 5
    classic = intercontinental_kaohsiung["room_snapshot"]["rooms"][0]
    assert classic["name_en"] == "Classic Room"
    assert classic["size_sqm_min"] == 36
    assert classic["size_sqm_max"] == 46
    assert max(room.get("size_sqm_max", room.get("size_sqm")) for room in intercontinental_kaohsiung["room_snapshot"]["rooms"]) == 210
    kaohsiung_marriott = by_id["kaohsiung_marriott"]
    assert kaohsiung_marriott["room_inventory"] == 700
    assert "service_charge_percent" not in kaohsiung_marriott
    assert len(kaohsiung_marriott["restaurants"]) == 10
    assert kaohsiung_marriott["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": True,
        "sauna": True,
        "steam_room": True,
    }
    facilities = kaohsiung_marriott["facilities_evidence"]
    assert set(facilities) == {"pool", "fitness", "spa", "sauna", "steam_room"}
    assert facilities["spa"]["source_url"].endswith("/SPA/Content")
    assert facilities["steam_room"]["source_url"].endswith("/Gym/Content/spa")
    assert "first Tuesday" in kaohsiung_marriott["facility_notes"]["en"]
    assert all("18" in note for note in kaohsiung_marriott["stay_times"]["notes"].values())
    marriott_club = kaohsiung_marriott["lounge"]
    assert marriott_club["available"] is True
    assert marriott_club["name"] == "行政酒廊 Executive Lounge"
    assert marriott_club["kind"] == "executive_lounge"
    assert marriott_club["source_type"] == "official"
    assert marriott_club["source_url"] == "https://www.khhmarriott.com/Rooms/Content/EXECUTIVE-LOUNGE_RTR"
    assert marriott_club["source_url"] in kaohsiung_marriott["source_urls"]
    assert all("19:00" in marriott_club[f"access_{lang}"] for lang in ("zh", "en", "ja"))
    assert "under 15" in marriott_club["access_en"]
    assert kaohsiung_marriott["room_snapshot"]["source_type"] == "official"
    assert len(kaohsiung_marriott["room_snapshot"]["rooms"]) == 7
    assert {room["name_en"] for room in kaohsiung_marriott["room_snapshot"]["rooms"]} >= {
        "Classic Room",
        "Premier Suite",
        "Executive Grand Suite",
    }
    assert min(room["size_sqm"] for room in kaohsiung_marriott["room_snapshot"]["rooms"]) == 46
    assert max(room["size_sqm"] for room in kaohsiung_marriott["room_snapshot"]["rooms"]) == 92
    hotel_nikko_kaohsiung = by_id["hotel_nikko_kaohsiung"]
    assert hotel_nikko_kaohsiung["room_inventory"] == 260
    nikko_stay = hotel_nikko_kaohsiung["stay_times"]
    assert (nikko_stay["check_in"], nikko_stay["check_out"]) == ("15:00", "12:00")
    assert nikko_stay["source_type"] == "official"
    assert nikko_stay["source_url"] == "https://www.nikkokaohsiung.com/terms/"
    assert nikko_stay["source_url"] in hotel_nikko_kaohsiung["source_urls"]
    assert nikko_stay["observed_at"] == "2026-12-01"
    assert "三分之一" in nikko_stay["notes"]["zh"]
    assert "hotel approval" in nikko_stay["notes"]["en"]
    assert "6時間超" in nikko_stay["notes"]["ja"]
    facilities = hotel_nikko_kaohsiung["facilities"]
    evidence = hotel_nikko_kaohsiung["facilities_evidence"]
    assert facilities["steam_room"] is None and facilities["spa"] is None
    for field, page in (("pool", "swimming-pool"), ("fitness", "gym"), ("sauna", "sauna")):
        assert facilities[field] is True
        source = evidence[field]["source_url"]
        assert evidence[field]["source_type"] == "official"
        assert source == f"https://www.nikkokaohsiung.com/facilities/{page}/"
        assert source in hotel_nikko_kaohsiung["source_urls"]
    assert all("21:30" in note for note in hotel_nikko_kaohsiung["facility_notes"].values())
    maintenance = hotel_nikko_kaohsiung["facility_notes"]
    assert all(all(value in note for value in ("2027", "12:00", "15:00")) for note in maintenance.values())
    assert "gym will remain open" in maintenance["en"]
    assert "sauna reopens January 7 at 12:00" in maintenance["en"]
    assert "pool reopens January 8 at 15:00" in maintenance["en"]
    assert "2026/12/15–12/20" in maintenance["zh"]
    assert all("1.25" in note and "150" in note for note in maintenance.values())
    assert "https://www.nikkokaohsiung.com/news/?page=1" in hotel_nikko_kaohsiung["source_urls"]
    assert "https://www.nikkokaohsiung.com/news/announcements/fitnessclub-announcement/" in hotel_nikko_kaohsiung["source_urls"]
    assert hotel_nikko_kaohsiung["service_charge_percent"] is None
    assert hotel_nikko_kaohsiung["service_charge_source_type"] == "pending"
    assert hotel_nikko_kaohsiung["service_charge_source_url"] == (
        "https://www.nikkokaohsiung.com/news/room-packages/esteelauder/"
    )
    assert hotel_nikko_kaohsiung["service_charge_source_url"] in hotel_nikko_kaohsiung["source_urls"]
    assert all("10%" in hotel_nikko_kaohsiung[f"service_charge_note_{lang}"] for lang in ("zh", "en", "ja"))
    assert len(hotel_nikko_kaohsiung["restaurants"]) == 5
    assert hotel_nikko_kaohsiung["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": None,
        "sauna": True,
        "steam_room": None,
    }
    nikko_club = hotel_nikko_kaohsiung["lounge"]
    assert nikko_club["available"] is True
    assert nikko_club["name"] == "日航行政酒廊"
    assert nikko_club["kind"] == "executive_lounge"
    assert nikko_club["source_type"] == "official"
    assert nikko_club["source_url"] == "https://www.nikkokaohsiung.com/nikkoclub/"
    assert nikko_club["source_url"] in hotel_nikko_kaohsiung["source_urls"]
    assert all("17:00" in nikko_club[f"access_{lang}"] for lang in ("zh", "en", "ja"))
    assert "under 12" in nikko_club["access_en"]
    assert hotel_nikko_kaohsiung["room_snapshot"]["source_type"] == "official"
    assert len(hotel_nikko_kaohsiung["room_snapshot"]["rooms"]) == 16
    snapshot = hotel_nikko_kaohsiung["room_snapshot"]
    rooms = {room["name_en"]: room for room in snapshot["rooms"]}
    assert all(room["name_en"] != room["name_ja"] for room in rooms.values())
    assert rooms["Classic Accessible Room"]["name_ja"] == "クラシックアクセシブルルーム"
    assert rooms["Premier Corner Twin Suite"]["name_ja"] == "プレミアコーナーツインスイート"
    assert snapshot["name_evidence"]["source_type"] == "official"
    assert set(snapshot["name_evidence"]["source_urls"]) <= set(hotel_nikko_kaohsiung["source_urls"])
    assert nikko_stay["extra_bed_evidence"]["source_url"].endswith("/room/classic-room/")
    assert all("1,000" in note for note in nikko_stay["notes"].values())
    assert rooms["Classic Accessible Room"]["stable_room_type_id"] == "rt_f145ee9ff5c21daa"
    assert rooms["Premier Corner Twin Suite"]["stable_room_type_id"] == "rt_9ee405ccb605679a"
    assert {room["name_en"] for room in hotel_nikko_kaohsiung["room_snapshot"]["rooms"]} >= {
        "Classic King Room",
        "Nikko Club King Room",
        "Premier Corner Twin Suite",
    }
    assert min(room["size_sqm"] for room in hotel_nikko_kaohsiung["room_snapshot"]["rooms"]) == 36
    assert max(room["size_sqm"] for room in hotel_nikko_kaohsiung["room_snapshot"]["rooms"]) == 126
    sheraton_hsinchu = by_id["sheraton_hsinchu"]
    assert sheraton_hsinchu["room_inventory"] == 770
    assert sheraton_hsinchu["service_charge_percent"] is None
    stay = sheraton_hsinchu["stay_times"]
    assert "check-in age is 18" in stay["notes"]["en"]
    assert "accessible routes to the fitness center" in stay["notes"]["en"]
    assert all("2.0" in note for note in stay["notes"].values())
    assert sheraton_hsinchu["service_charge_source_type"] == "pending"
    assert sheraton_hsinchu["service_charge_source_url"] == (
        "https://www.sheraton-hsinchu.com/zh-tw/websev?cat=news&id=819"
    )
    assert sheraton_hsinchu["service_charge_source_url"] in sheraton_hsinchu["source_urls"]
    assert all("10%" in sheraton_hsinchu[f"service_charge_note_{lang}"] for lang in ("zh", "en", "ja"))
    assert len(sheraton_hsinchu["restaurants"]) == 7
    assert sheraton_hsinchu["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": None,
        "sauna": True,
        "steam_room": True,
    }
    hsinchu_facilities = sheraton_hsinchu["facilities_evidence"]
    assert set(hsinchu_facilities) == {"pool", "fitness", "sauna", "steam_room"}
    assert hsinchu_facilities["pool"]["source_url"].endswith("cat=page&id=19")
    assert hsinchu_facilities["steam_room"]["source_url"].endswith("cat=page&id=20")
    assert all("09:00" in note and "12:00" in note for note in sheraton_hsinchu["facility_notes"].values())
    assert any(url.endswith("cat=news&id=371") for url in sheraton_hsinchu["source_urls"])
    club = sheraton_hsinchu["lounge"]
    assert club["available"] is True
    assert club["name"] == "行政貴賓廳 Sheraton Club"
    assert club["kind"] == "executive_lounge"
    assert club["source_type"] == "official"
    assert club["source_url"] == "https://www.sheraton-hsinchu.com/zh-tw/websev?cat=page&id=21"
    assert club["source_url"] in sheraton_hsinchu["source_urls"]
    assert all("19:15" in club[f"access_{lang}"] for lang in ("zh", "en", "ja"))
    assert "aged 18 or older" in club["access_en"]
    assert sheraton_hsinchu["room_snapshot"]["source_type"] == "official"
    assert len(sheraton_hsinchu["room_snapshot"]["rooms"]) == 8
    assert {room["name_en"] for room in sheraton_hsinchu["room_snapshot"]["rooms"]} >= {
        "Deluxe Room",
        "Sheraton Suite",
        "Presidential Suite",
        "BoBo Themed Room",
    }
    assert min(room["size_sqm"] for room in sheraton_hsinchu["room_snapshot"]["rooms"]) == 40
    assert max(room["size_sqm"] for room in sheraton_hsinchu["room_snapshot"]["rooms"]) == 231
    radium_kagaya = by_id["radium_kagaya_taipei"]
    assert radium_kagaya["verified_at"] == "2026-10-21"
    assert radium_kagaya["room_inventory"] == 90
    shuttle = radium_kagaya["stay_times"]["transport_evidence"]
    assert shuttle["source_type"] == "official"
    assert shuttle["source_url"].endswith("/traffic/")
    assert shuttle["source_url"] in radium_kagaya["source_urls"]
    assert "捷運北投站 1 號出口" in radium_kagaya["stay_times"]["notes"]["zh"]
    assert "the day before" in radium_kagaya["stay_times"]["notes"]["en"]
    holiday = radium_kagaya["service_charge_package_evidence"]
    assert holiday["source_type"] == "official"
    assert holiday["source_url"] in radium_kagaya["source_urls"]
    assert all("10%" in radium_kagaya[f"service_charge_note_{lang}"] for lang in ("zh", "en", "ja"))
    assert radium_kagaya["service_charge_percent"] == 10
    assert radium_kagaya["service_charge_source_type"] == "official"
    assert radium_kagaya["service_charge_source_url"].endswith("/rooms/special-suites/")
    assert len(radium_kagaya["restaurants"]) == 3
    assert radium_kagaya["facilities"] == {
        "pool": None,
        "fitness": None,
        "spa": True,
        "sauna": True,
        "steam_room": True,
    }
    assert radium_kagaya["lounge"] == {
        "available": False,
        "name": None,
        "kind": "none",
    }
    assert "溫泉浴池屬泡湯設施，不列為游泳池" in radium_kagaya["facility_notes"]["zh"]
    assert "remain pending" in radium_kagaya["facility_notes"]["en"]
    evidence = radium_kagaya["facilities_evidence"]
    assert evidence["steam_room"] == evidence["sauna"]
    assert evidence["sauna"]["source_type"] == "official"
    assert evidence["sauna"]["source_url"] in radium_kagaya["source_urls"]
    assert all("22:00" in radium_kagaya["facility_notes"][lang] for lang in ("zh", "en", "ja"))
    assert "男女浴場每日對調" in radium_kagaya["facility_notes"]["zh"]
    assert evidence["spa"]["source_type"] == "official"
    assert evidence["spa"]["source_url"].endswith("/spring/4f-white-sulfur-public-hot-spring/")
    assert "https://www.kagaya.com.tw/spring/5f-private-hot-spring/" in radium_kagaya["source_urls"]
    notes = radium_kagaya["facility_notes"]
    assert "訂位保留 10 分鐘" in notes["zh"]
    assert "held for 10 minutes" in notes["en"]
    assert "取り置きは10分間" in notes["ja"]
    assert "unlimited access" in radium_kagaya["facility_notes"]["en"]
    assert radium_kagaya["room_snapshot"]["source_type"] == "official"
    assert radium_kagaya["room_snapshot"]["observed_at"] == "2026-10-07"
    assert len(radium_kagaya["room_snapshot"]["rooms"]) == 9
    assert {room["name_en"] for room in radium_kagaya["room_snapshot"]["rooms"]} >= {
        "Mixed Standard Suite (No View)",
        "Semi-Open Hot Spring Executive Suite",
        "Grand Special Suite",
    }
    assert min(room.get("size_sqm_min", room.get("size_sqm")) for room in radium_kagaya["room_snapshot"]["rooms"]) == 43
    assert max(room.get("size_sqm_max", room.get("size_sqm")) for room in radium_kagaya["room_snapshot"]["rooms"]) == 105
    kagaya_counts = {
        room["name_en"]: room.get("room_count")
        for room in radium_kagaya["room_snapshot"]["rooms"]
    }
    assert kagaya_counts["Japanese Standard Suite (No View)"] == 6
    assert kagaya_counts["Park Side View Mixed Deluxe Suite"] == 32
    assert kagaya_counts["Semi-Open Hot Spring Executive Suite"] == 8
    assert kagaya_counts["Grand Special Suite"] == 1
    assert kagaya_counts["Mixed Standard Suite Twin (With Terrace)"] is None
    assert "combines" in radium_kagaya["room_snapshot"]["count_note_en"]
    grand_view = by_id["grand_view_resort_beitou"]
    assert grand_view["room_inventory"] == 66
    assert grand_view["service_charge_percent"] is None
    assert grand_view["service_charge_source_type"] == "pending"
    assert grand_view["service_charge_source_url"] in grand_view["source_urls"]
    assert "extra-person and extra-bed fees" in grand_view["service_charge_note_en"]
    assert grand_view["facilities_evidence"].keys() == grand_view["facilities"].keys()
    for evidence in grand_view["facilities_evidence"].values():
        assert evidence["source_type"] == "official"
        assert evidence["source_url"] in grand_view["source_urls"]
    for lang in ("zh", "en", "ja"):
        assert "21:30" in grand_view["facility_notes"][lang]
        assert all(time in grand_view["facility_notes"][lang] for time in ("22:30", "11:00", "15:00"))
    assert grand_view["verified_at"] == "2026-12-04"
    assert any("booking.com/hotel/tw/grand-view-resort-beitou" in url for url in grand_view["source_urls"])
    assert len(grand_view["restaurants"]) == 3
    assert grand_view["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": True,
        "sauna": True,
        "steam_room": True,
    }
    assert grand_view["lounge"] == {
        "available": False,
        "name": None,
        "kind": "none",
    }
    assert grand_view["room_snapshot"]["source_type"] == "official"
    assert len(grand_view["room_snapshot"]["rooms"]) == 8
    assert {room["name_en"] for room in grand_view["room_snapshot"]["rooms"]} >= {
        "Superior Room",
        "You-Ya Suite",
        "Grand View Suite 503",
    }
    assert min(room["size_sqm"] for room in grand_view["room_snapshot"]["rooms"]) == 50
    assert max(room["size_sqm"] for room in grand_view["room_snapshot"]["rooms"]) == 116
    kimpton = by_id["kimpton_da_an"]
    assert kimpton["verified_at"] == "2026-11-19"
    assert kimpton["stay_times"]["observed_at"] == "2026-12-03"
    assert "18" in kimpton["stay_times"]["notes"]["en"]
    assert "one vehicle" in kimpton["stay_times"]["notes"]["en"]
    assert kimpton["room_inventory"] == 129
    assert "service_charge_percent" not in kimpton
    assert len(kimpton["restaurants"]) == 1
    assert kimpton["facilities"] == {
        "pool": False,
        "fitness": True,
        "spa": None,
        "sauna": None,
        "steam_room": None,
    }
    for key in ("pool", "fitness"):
        evidence = kimpton["facilities_evidence"][key]
        assert evidence["source_type"] == "official"
        assert evidence["source_url"] in kimpton["source_urls"]
    assert "24 hours" in kimpton["facility_notes"]["en"]
    assert "two pets" in kimpton["facility_notes"]["en"]
    living_room = kimpton["lounge"]
    assert living_room["available"]
    assert living_room["name"] == "Hotel Living Room"
    assert living_room["kind"] == "lobby_lounge"
    assert living_room["source_type"] == "official"
    assert living_room["source_url"].endswith("/hoteldetail/dining")
    assert living_room["source_url"] in kimpton["source_urls"]
    assert all("Evening Social Hour" in living_room[f"access_{lang}"] for lang in ("zh", "en", "ja"))
    assert kimpton["room_snapshot"]["source_type"] == "official"
    assert kimpton["room_snapshot"]["observed_at"] == "2026-11-19"
    assert len(kimpton["room_snapshot"]["rooms"]) == 3
    assert {room["name_en"] for room in kimpton["room_snapshot"]["rooms"]} == {
        "Essential Room",
        "Premium Room",
        "Suite",
    }
    assert min(room.get("size_sqm_min", room.get("size_sqm")) for room in kimpton["room_snapshot"]["rooms"]) == 32
    assert max(room.get("size_sqm_max", room.get("size_sqm")) for room in kimpton["room_snapshot"]["rooms"]) == 58
    assert any("/jp/ja/" in url and url.endswith("/rooms") for url in kimpton["source_urls"])
    humble_house = by_id["humble_house_taipei"]
    assert humble_house["room_inventory"] == 235
    assert humble_house["service_charge_percent"] == 10
    assert humble_house["service_charge_source_type"] == "official"
    assert humble_house["service_charge_source_url"] == "https://www.humblehousehotels.com/en/websev?cat=page&id=7"
    assert {venue["name"] for venue in humble_house["restaurants"]} == {"LA FARFALLA", "THE TERRACE"}
    for key in ("fitness", "spa"):
        evidence = humble_house["facilities_evidence"][key]
        assert evidence["source_type"] == "official"
        assert evidence["source_url"] in humble_house["source_urls"]
    assert "aged 16 and older" in humble_house["facility_notes"]["en"]
    for note in humble_house["facility_notes"].values():
        assert "10:00" in note and "19:00" in note
    assert humble_house["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": True,
        "sauna": None,
        "steam_room": None,
    }
    assert humble_house["verified_at"] == "2026-11-13"
    assert humble_house["stay_times"]["source_url"].endswith("/tsaqqqq-humble-house-taipei/hotel-info/")
    assert humble_house["lounge"] == {"available": None, "name": None, "kind": "unknown"}
    assert "室外游泳池與健身中心" in humble_house["facility_notes"]["zh"]
    assert "屋外プールとフィットネスセンター" in humble_house["facility_notes"]["ja"]
    pool_source = "https://www.humblehousehotels.com/en/websev?cat=page&id=17"
    assert humble_house["facilities_evidence"]["pool"] == {
        "source_type": "official",
        "source_url": pool_source,
        "observed_at": "2026-12-01",
    }
    assert pool_source in humble_house["source_urls"]
    assert "https://www.humblehousehotels.com/zh-tw/websev" in humble_house["source_urls"]
    assert all(
        all(value in note for value in ("2026-11-01", "2027-03-31", "13:30"))
        for note in humble_house["facility_notes"].values()
    )
    assert humble_house["room_snapshot"]["source_type"] == "official"
    assert len(humble_house["room_snapshot"]["rooms"]) == 10
    assert {room["name_zh"] for room in humble_house["room_snapshot"]["rooms"]} >= {
        "豪華客房",
        "景隅尊貴客房",
        "艾麗套房",
        "寒舍套房",
    }
    assert min(room["size_sqm"] for room in humble_house["room_snapshot"]["rooms"]) == 26
    assert max(room["size_sqm"] for room in humble_house["room_snapshot"]["rooms"]) == 136
    indigo = by_id["indigo_taipei_north"]
    assert indigo["facilities"]["pool"] is False
    indigo_fitness_source = (
        "https://www.ihg.com/hotelindigo/hotels/us/en/taipei/tpent/hoteldetail/amenities"
    )
    assert indigo["facilities_evidence"]["fitness"] == {
        "source_type": "official",
        "source_url": indigo_fitness_source,
        "observed_at": "2026-12-01",
    }
    assert indigo_fitness_source in indigo["source_urls"]
    assert "24 小時" in indigo["facility_notes"]["zh"]
    assert "one vehicle per room" in indigo["facility_notes"]["en"]
    assert "空き状況" in indigo["facility_notes"]["ja"]
    assert indigo["facilities_evidence"]["pool"]["source_type"] == "official"
    assert indigo["facilities_evidence"]["pool"]["source_url"] == "https://www.ihg.com/hotelindigo/hotels/us/en/taipei/tpent/hoteldetail"
    assert indigo["facilities"]["spa"] is None
    assert indigo["verified_at"] == "2026-11-19"
    assert indigo["stay_times"]["observed_at"] == "2026-12-03"
    assert all("18" in note for note in indigo["stay_times"]["notes"].values())
    assert "two accessible rooms" in indigo["facility_notes"]["en"]
    assert "guide dogs and service animals only" in indigo["facility_notes"]["en"]
    assert "https://www.ihg.com/hotelindigo/hotels/us/en/taipei/tpent/hoteldetail/directions" in indigo["source_urls"]
    assert "/tw/zh/" in indigo["stay_times"]["source_url"]
    assert indigo["room_inventory"] == 149
    assert "service_charge_percent" not in indigo
    assert len(indigo["restaurants"]) == 2
    assert indigo["facilities"] == {
        "pool": False,
        "fitness": True,
        "spa": None,
        "sauna": None,
        "steam_room": None,
    }
    assert indigo["lounge"] == {"available": None, "name": None, "kind": "unknown"}
    assert indigo["room_snapshot"]["source_type"] == "ota"
    assert len(indigo["room_snapshot"]["rooms"]) == 5
    assert {room["size_sqm"] for room in indigo["room_snapshot"]["rooms"]} == {35, 40, 60, 73, 135}
    assert any("/jp/ja/" in url and url.endswith("/rooms") for url in indigo["source_urls"])
    sheraton_taipei = by_id["sheraton_grand_taipei"]
    assert "January and February" in sheraton_taipei["facility_notes"]["en"]
    assert "aged 15 and up" in sheraton_taipei["facility_notes"]["en"]
    assert sheraton_taipei["facilities_evidence"]["steam_room"]["source_type"] == "official"
    assert "18" in sheraton_taipei["stay_times"]["notes"]["en"]
    assert sheraton_taipei["room_inventory"] == 683
    assert sheraton_taipei["service_charge_percent"] is None
    assert sheraton_taipei["service_charge_source_type"] == "pending"
    assert sheraton_taipei["service_charge_source_url"] == "https://en.rocdown-syndrome.org.tw/news_detail/1603"
    assert sheraton_taipei["service_charge_source_url"] in sheraton_taipei["source_urls"]
    assert len(sheraton_taipei["restaurants"]) == 10
    assert sheraton_taipei["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": True,
        "sauna": True,
        "steam_room": True,
    }
    assert sheraton_taipei["lounge"]["available"] is True
    assert sheraton_taipei["lounge"]["name"] == "Sheraton Club Lounge"
    assert sheraton_taipei["lounge"]["kind"] == "executive_lounge"
    assert sheraton_taipei["lounge"]["source_type"] == "official"
    assert sheraton_taipei["lounge"]["source_url"] == (
        "https://www.marriott.com/en-us/hotels/tpest-sheraton-grand-taipei-hotel/overview/"
    )
    assert sheraton_taipei["lounge"]["source_url"] in sheraton_taipei["source_urls"]
    assert "12 歲以上" in sheraton_taipei["lounge"]["access_zh"]
    assert "one guest" in sheraton_taipei["lounge"]["access_en"]
    assert "12歳以上" in sheraton_taipei["lounge"]["access_ja"]
    assert sheraton_taipei["room_snapshot"]["source_type"] == "official"
    assert len(sheraton_taipei["room_snapshot"]["rooms"]) == 14
    assert min(room["size_sqm"] for room in sheraton_taipei["room_snapshot"]["rooms"]) == 32
    assert max(room["size_sqm"] for room in sheraton_taipei["room_snapshot"]["rooms"]) == 562
    courtyard_taipei = by_id["courtyard_taipei"]
    assert courtyard_taipei["room_inventory"] == 465
    assert courtyard_taipei["service_charge_percent"] == 10
    assert courtyard_taipei["service_charge_source_type"] == "observed"
    assert "no additional 10% charge" in courtyard_taipei["service_charge_note_en"]
    assert "https://courtyardtaipei.com.tw/newsPage/196" in courtyard_taipei["source_urls"]
    assert courtyard_taipei["facilities_evidence"]["spa"]["source_url"] == "https://courtyardtaipei.com.tw/floor"
    assert "10:00–22:00" in courtyard_taipei["facility_notes"]["en"]
    assert "18" in courtyard_taipei["stay_times"]["notes"]["en"]
    assert "legal guardians" in courtyard_taipei["stay_times"]["notes"]["en"]
    assert "https://www.courtyardtaipei.com.tw/newsPage/151" in courtyard_taipei["source_urls"]
    assert all("13:00" in courtyard_taipei["lounge"][f"access_{lang}"] for lang in ("zh", "en", "ja"))
    assert courtyard_taipei["service_charge_observed_at"] == "2026-10-14"
    assert courtyard_taipei["service_charge_source_url"].startswith(
        "https://www.booking.com/hotel/tw/courtyard-by-marriott-taipei"
    )
    assert len(courtyard_taipei["restaurants"]) == 3
    assert courtyard_taipei["facilities"] == {
        "pool": False,
        "fitness": True,
        "spa": True,
        "sauna": None,
        "steam_room": None,
    }
    courtyard_club = courtyard_taipei["lounge"]
    assert courtyard_club["available"] is True
    assert courtyard_club["name"] == "行政貴賓廳 Executive Lounge"
    assert courtyard_club["kind"] == "executive_lounge"
    assert courtyard_club["source_type"] == "official"
    assert courtyard_club["source_url"] == "https://courtyardtaipei.com.tw/floor"
    assert courtyard_club["source_url"] in courtyard_taipei["source_urls"]
    assert all("18:00" in courtyard_club[f"access_{lang}"] for lang in ("zh", "en", "ja"))
    assert "seventh floor" in courtyard_club["access_en"]
    assert courtyard_taipei["room_snapshot"]["source_type"] == "official"
    assert len(courtyard_taipei["room_snapshot"]["rooms"]) == 7
    assert min(room["size_sqm"] for room in courtyard_taipei["room_snapshot"]["rooms"]) == 35
    assert max(room["size_sqm"] for room in courtyard_taipei["room_snapshot"]["rooms"]) == 168
    resonance = by_id["hotel_resonance_taipei"]
    assert resonance["room_inventory"] == 175
    stay = resonance["stay_times"]
    assert stay["source_type"] == "official"
    assert stay["source_url"] == "https://www.hilton.com/en/hotels/tsaupup-hotel-resonance-taipei/hotel-info/"
    assert stay["source_url"] in resonance["source_urls"]
    assert stay["observed_at"] == "2026-12-03"
    assert all("500" in note for note in stay["notes"].values())
    assert "charging" in stay["notes"]["en"]
    assert resonance["service_charge_percent"] == 10
    assert resonance["service_charge_source_type"] == "observed"
    assert len(resonance["restaurants"]) == 1
    assert resonance["facilities"] == {
        "pool": None,
        "fitness": True,
        "spa": True,
        "sauna": None,
        "steam_room": None,
    }
    assert resonance["lounge"] == {
        "available": None,
        "name": None,
        "kind": "unknown",
    }
    assert "24-hour fitness center" in resonance["facility_notes"]["en"]
    assert "rather than being inferred as unavailable" in resonance["facility_notes"]["en"]
    snapshot = resonance["room_snapshot"]
    registry = "https://media.taiwan.net.tw/en-us/portal/travel/details/hotel_a15010000h_028176"
    assert snapshot["source_type"] == "government_registry"
    assert snapshot["source_url"] == registry
    assert snapshot["observed_at"] == "2026-12-03"
    assert registry in resonance["source_urls"]
    assert {room["name_en"]: room["size_sqm"] for room in snapshot["rooms"]} == {
        "King Guest Room": 30,
        "Twin Guest Room": 30,
        "Accessible King Room": 30,
        "King Corner Room": 34,
        "Twin Corner Room": 34,
        "King Deluxe Room": 40,
        "King Premium Room": 45,
        "King Times Suite": 52,
    }
    assert "government_registry:T[lang].registrySnapshot" in html
    assert "交通部觀光署資料" in html
    assert len(resonance["room_snapshot"]["rooms"]) == 8
    assert {room["size_sqm"] for room in resonance["room_snapshot"]["rooms"]} == {30, 34, 40, 45, 52}
    episode = by_id["episode_daan_taipei"]
    assert episode["facilities_evidence"]["fitness"]["source_type"] == "official"
    assert episode["facilities_evidence"]["fitness"]["source_url"] in episode["source_urls"]
    lounge = episode["lounge"]
    assert lounge["kind"] == "guest_living_room"
    assert lounge["hours"] == "24 hours"
    assert lounge["source_type"] == "official"
    assert lounge["source_url"].endswith("/tpejd-jdv-episode-daan-taipei/dining")
    assert lounge["source_url"] in episode["source_urls"]
    for lang in ("zh", "en", "ja"):
        assert all(time in lounge[f"access_{lang}"] for time in ("15:00", "23:00", "01:00"))
    assert "at least two days in advance" in episode["facility_notes"]["en"]
    assert all("81" in note for note in episode["facility_notes"].values())
    assert "accessible routes from the public entrance" in episode["facility_notes"]["en"]
    assert "Service animals are welcome" in episode["facility_notes"]["en"]
    assert "https://www.hyatt.com/jdv-by-hyatt/en-US/tpejd-jdv-episode-daan-taipei/hotel-info" in episode["source_urls"]
    assert "https://www.hyatt.com/jdv-by-hyatt/en-US/tpejd-jdv-episode-daan-taipei/policies" in episode["source_urls"]
    hsinchu_episode = by_id["episode_hsinchu"]
    fitness = hsinchu_episode["facilities_evidence"]["fitness"]
    assert fitness["source_type"] == "official"
    assert fitness["source_url"].endswith("/hsujd-episode-hsinchu")
    assert fitness["source_url"] in hsinchu_episode["source_urls"]
    assert "24 hours" in hsinchu_episode["facility_notes"]["en"]
    social = hsinchu_episode["lounge"]
    assert social["kind"] == "guest_living_room"
    assert social["hours"] == "10:00–22:30"
    assert social["source_type"] == "official"
    assert social["source_url"].endswith("/hsujd-episode-hsinchu/dining")
    assert social["source_url"] in hsinchu_episode["source_urls"]
    for lang in ("zh", "en", "ja"):
        assert all(time in social[f"access_{lang}"] for time in ("10:00", "22:30", "17:00", "19:00"))
    renaissance = by_id["renaissance_taipei_shihlin"]
    assert renaissance["room_inventory"] == 104
    assert renaissance["stay_times"]["observed_at"] == "2026-12-13"
    assert "check-in age is 18" in renaissance["stay_times"]["notes"]["en"]
    assert "accessible route to the rooftop pool" in renaissance["stay_times"]["notes"]["en"]
    assert "service_charge_percent" not in renaissance
    assert renaissance["service_charge_source_type"] == "pending"
    assert renaissance["service_charge_source_url"] == "https://hotel.gobooking.com.tw/zh-TW/RENSL/Packages/Details/b527811c-fd34-42dd-b3c9-9780994928c6"
    assert renaissance["service_charge_source_url"] in renaissance["source_urls"]
    for lang in ("zh", "en", "ja"):
        note = renaissance[f"service_charge_note_{lang}"]
        assert all(term in note for term in ("10%", "5%", "2027"))
    assert len(renaissance["restaurants"]) == 4
    assert renaissance["facilities"] == {
        "pool": True,
        "fitness": True,
        "spa": None,
        "sauna": True,
        "steam_room": None,
    }
    assert set(renaissance["facilities_evidence"]) == {"pool", "fitness", "sauna"}
    for evidence in renaissance["facilities_evidence"].values():
        assert evidence["source_type"] == "official"
        assert evidence["source_url"] in renaissance["source_urls"]
    for note in renaissance["facility_notes"].values():
        assert all(time in note for time in ("09:00", "17:30", "12:00", "13:00", "06:00", "22:00"))
    renaissance_lounge = renaissance["lounge"]
    assert renaissance_lounge["available"] is True
    assert renaissance_lounge["name"] == "行政酒廊 Executive Lounge"
    assert renaissance_lounge["kind"] == "executive_lounge"
    assert renaissance_lounge["source_type"] == "official"
    assert renaissance_lounge["source_url"] == (
        "https://www.renaissancetaipei.com/%E9%A3%AF%E5%BA%97%E8%A8%AD%E6%96%BD"
    )
    assert renaissance_lounge["source_url"] in renaissance["source_urls"]
    assert renaissance_lounge["observed_at"] == "2026-12-13"
    assert "年滿 13 歲" in renaissance_lounge["access_zh"]
    assert "Titanium" in renaissance_lounge["access_en"]
    assert "13歳以上" in renaissance_lounge["access_ja"]
    assert all(
        "19:50" in renaissance_lounge[f"access_{lang}"] for lang in ("zh", "en", "ja")
    )
    assert renaissance["stay_times"]["source_url"] == (
        "https://www.marriott.com/en-us/hotels/tpesh-renaissance-taipei-shihlin-hotel/overview/"
    )
    assert renaissance["room_snapshot"]["source_type"] == "official"
    assert len(renaissance["room_snapshot"]["rooms"]) == 7
    assert {room["size_sqm"] for room in renaissance["room_snapshot"]["rooms"]} == {31, 86, 126}
    proverbs = by_id["hotel_proverbs_taipei"]
    assert proverbs["room_inventory"] == 42
    assert proverbs["service_charge_percent"] == 10
    assert proverbs["service_charge_source_type"] == "official"
    assert proverbs["service_charge_source_url"].endswith(".pdf")
    assert len(proverbs["restaurants"]) == 2
    assert proverbs["facilities"] == {
        "pool": True,
        "fitness": None,
        "spa": None,
        "sauna": None,
        "steam_room": None,
    }
    assert "06:30–21:00" in proverbs["facility_notes"]["zh"]
    assert [room["name_zh"] for room in proverbs["room_snapshot"]["rooms"]] == [
        "都會客房",
        "精采客房",
        "豪華客房",
        "卓越客房",
        "賦樂客房",
    ]
    assert [room["name_ja"] for room in proverbs["room_snapshot"]["rooms"]] == [
        "アーバンルーム",
        "クラシックルーム",
        "デラックスルーム",
        "プレミアムルーム",
        "プロバーブルーム",
    ]
    assert proverbs["lounge"] == {"available": False, "name": None, "kind": "none"}
    assert proverbs["room_snapshot"]["source_type"] == "official"
    assert len(proverbs["room_snapshot"]["rooms"]) == 5
    assert {room["size_sqm"] for room in proverbs["room_snapshot"]["rooms"]} == {33, 37, 38, 41, 49}
    assert "service_charge_source_type==='observed'?'observed':'official'" in html
    assert "room.aliases_zh||[]" in html
    assert "Math.abs(item.sizeMin-min)<=1" in html


def test_traditional_chinese_hotel_names_cover_the_registered_catalog_exactly():
    hotels = json.loads(Path("public/data/hotels.json").read_text(encoding="utf-8"))["hotels"]
    names = json.loads(
        Path("public/data/hotel_names_zh.json").read_text(encoding="utf-8")
    )["names"]
    hotel_ids = [hotel["id"] for hotel in hotels]

    assert len(hotel_ids) == len(set(hotel_ids)) == 81
    assert set(names) == set(hotel_ids)
    assert all(isinstance(name, str) and name.strip() for name in names.values())
    assert all(any("\u4e00" <= char <= "\u9fff" for char in name) for name in names.values())
    assert names["tango_hotel_taipei_fuhsing"] == "天閣台北復興"
    assert names["k_hotel_taipei_changan"] == "柯達大飯店 台北長安"
    assert names["united_hotel_taipei"] == "國聯大飯店"


def test_rate_dashboards_share_the_canonical_traditional_chinese_name_asset():
    for page in ("public/index.html", "public/history.html"):
        html = Path(page).read_text(encoding="utf-8")

        assert "./data/hotel_names_zh.json" in html
        assert "let hotelNamesZh={};" in html
        assert "hotelNamesZh=nameData.names||{}" in html
        assert "HOTEL_NAMES_ZH" not in html


def test_hotel_profile_page_supports_sorting_rate_filter_and_city_colors():
    html = Path("public/hotels.html").read_text(encoding="utf-8")

    assert 'id="rateStatus"' in html
    assert 'id="sort"' in html
    assert 'class="sort-button" data-sort="name"' in html
    assert 'class="sort-button" data-sort="geo"' in html
    assert "function sortHotels(items)" in html
    assert "CITY_COLORS=" in html
    assert 'class="city-row ${upcoming' in html
    assert 'class="city-badge"' in html
    assert "rateStatus==='with'" in html
    assert "function loungeDetail(profile)" in html
    assert "const access=lounge[`access_${lang}`]||lounge.access_en" in html
    assert "esc(access)" in html
    assert "upcoming?T[lang].projectSource:T[lang].profileSource" in html
    assert "officialNotListed:'官網未列'" in html
    assert "return note?{value:null,note}:null" in html
    assert "value:10,source:'estimate'" not in html
    assert "「—」表示資料不足，不代表沒有" in html
    assert "const COMPARISON_FILTER_IDS=['city','affiliation','feature','verification','rateStatus']" in html
    assert "function comparisonItemMatches(item,state)" in html
    assert "function updateComparisonFilterCounts()" in html
    assert "option.textContent=`${comparisonFilterOptionLabel(id,option.value)} (${count})`" in html
    assert "updateComparisonFilterCounts();" in html


def test_hotel_profile_comparison_rows_open_details_without_horizontal_scrolling():
    html = Path("public/hotels.html").read_text(encoding="utf-8")

    assert ".hotel-select-row{cursor:pointer" in html
    assert "#hotelComparison th:first-child,#hotelComparison td:first-child{position:sticky;left:0" in html
    assert ".hotel-row-actions{display:flex" in html
    assert ".table-wrap>table{min-width:0;table-layout:fixed}" in html
    assert ".table-wrap>table{min-width:1280px}" not in html
    assert "@media(max-width:980px)" in html
    assert "${T[lang].hotel}／${T[lang].dataStatus}／${T[lang].view}" in html
    assert "while(statusCell.firstChild)actions.appendChild(statusCell.firstChild)" in html
    assert "actions.appendChild(button)" in html
    assert 'colspan="11"' in html
    assert "function bindCurrentComparisonControls()" in html
    assert "event.stopImmediatePropagation();renderTable()},{capture:true}" in html
    assert ".hotel-select-row:hover,.hotel-select-row:focus" in html
    assert "function activateComparisonRows()" in html
    assert "row.tabIndex=0" in html
    assert "row.setAttribute('role','button')" in html
    assert "event.target.closest('a,button,input,select,textarea,label,summary')" in html
    assert "event.key!=='Enter'&&event.key!==' '" in html
    assert "history.replaceState(null,'',`#${encodeURIComponent(hotelId)}`)" in html
    assert "membersOnlyLounge" in html
    assert "value==null" in html


def test_profile_and_map_summary_metrics_use_compact_layout():
    profiles_html = Path("public/hotels.html").read_text(encoding="utf-8")
    map_html = Path("public/map.html").read_text(encoding="utf-8")

    assert ".metric{display:flex;align-items:baseline;justify-content:center;gap:10px;padding:8px 14px" in profiles_html
    assert ".metric-value{margin:0;font:20px/1.15" in profiles_html
    assert 'id="compact-map-summary"' in map_html
    assert ".metric{display:flex;align-items:baseline;justify-content:center;gap:9px;padding:8px 10px}" in map_html
    assert ".metric-value{margin:0;font-size:20px;line-height:1.15}" in map_html


def test_hotel_profile_page_lists_upcoming_luxury_hotels_separately():
    html = Path("public/hotels.html").read_text(encoding="utf-8")
    upcoming = json.loads(Path("public/data/upcoming_hotels.json").read_text(encoding="utf-8"))
    by_id = {hotel["id"]: hotel for hotel in upcoming["hotels"]}

    assert set(by_id) >= {
        "four_seasons_taipei",
        "hyatt_centric_east_taipei",
        "park_hyatt_taipei",
        "andaz_taipei",
        "ambassador_palace_hotel_taipei",
        "jw_marriott_taichung",
        "andaz_taichung",
        "kempinski_taichung",
        "capella_kenting",
        "hyatt_regency_kaohsiung",
    }
    assert all(hotel["opening_status"] == "upcoming" for hotel in by_id.values())
    sheraton = by_id["sheraton_new_taipei_xinzhuang"]
    assert sheraton["city"] == "New Taipei"
    assert sheraton["district"] == "Xinzhuang"
    assert sheraton["planned_rooms"] == 146
    assert sheraton["planned_restaurants_bars"] == 2
    assert sheraton["source_urls"][0] == "https://www.marriott.com/en-us/hotels/tpesx-sheraton-new-taipei-xinzhuang/overview/"
    for lang in ("zh", "en", "ja"):
        assert "2027" in sheraton[f"expected_opening_{lang}"]
        highlights = " ".join(sheraton[f"project_highlights_{lang}"])
        assert all(term in highlights for term in ("146", "Daily Social", "15:00", "12:00"))
    portrait = by_id["portrait_taipei"]
    assert portrait["district"] == "Zhongzheng"
    assert portrait["planned_rooms"] == 80
    assert "2027 年初" in portrait["expected_opening_zh"]
    assert portrait["source_urls"][0] == "https://www.gq.com.tw/article/portrait-hotel"
    for lang in ("zh", "en", "ja"):
        highlights = " ".join(portrait[f"project_highlights_{lang}"])
        assert all(term in highlights for term in ("80", "11", "SHŌEN", "1953"))
    voco = by_id["voco_taipei_shihlin"]
    assert voco["district"] == "Shilin"
    assert voco["planned_rooms"] is None
    assert "2027 年第 2 季" in voco["expected_opening_zh"]
    assert "https://www.ihg.com/voco/hotels/pt/pt/taipei-city/tpets/hoteldetail" in voco["source_urls"]
    assert (
        "https://www.ihgplc.com/en/news-and-media/news-releases/2026/"
        "ihg-hotels-and-resorts-expands-in-the-taiwan-market-with-new-hotel-signings-and-enhances-digital-member-services"
    ) in voco["source_urls"]
    assert "https://www.shihlin.com.tw/download/2025/20251222rsc.pdf#page=14" in voco["source_urls"]
    for lang in ("zh", "en", "ja"):
        highlights = voco[f"project_highlights_{lang}"]
        assert all(term in highlights[0] for term in ("2027", "120", "122"))
        assert any("15:00" in note and "12:00" in note for note in highlights)
        assert "12" in highlights[1]
        sister_brand = "智選假日酒店" if lang == "zh" else "Holiday Inn Express Taipei Shihlin"
        assert any(sister_brand in note for note in highlights)
    voco_base = "https://www.ihg.com/voco/hotels/tw/zh/taipei-city/tpets/hoteldetail"
    assert voco["source_urls"][0] == voco_base
    assert f"{voco_base}/amenities" in voco["source_urls"]
    assert "FAQ" in voco["project_highlights_en"][2]
    assert "Dining operations and venue names are pending confirmation" in voco["project_highlights_en"][2]
    shilin_express = by_id["holiday_inn_express_taipei_shihlin"]
    assert shilin_express["address_zh"] == "台北市士林區福德路 18 號"
    assert shilin_express["planned_rooms"] == 71
    assert "Self-service laundry" in shilin_express["planned_facilities"]
    assert "third-quarter 2027" in shilin_express["expected_opening_en"]
    assert any(url.endswith("/tpesh/hoteldetail/amenities") for url in shilin_express["source_urls"])
    for lang in ("zh", "en", "ja"):
        highlights = " ".join(shilin_express[f"project_highlights_{lang}"])
        assert all(term in highlights for term in ("71", "14:00", "12:00"))
    hualuxe = by_id["hualuxe_taipei"]
    assert hualuxe["name_zh"] == "台北福容華邑酒店"
    assert hualuxe["district"] == "Datong"
    assert hualuxe["planned_rooms"] is None
    assert "2027 年第 1 季" in hualuxe["expected_opening_zh"]
    assert "first-quarter 2027" in hualuxe["expected_opening_en"]
    assert "2027年第1四半期" in hualuxe["expected_opening_ja"]
    assert "https://money.udn.com/money/story/5612/9664790" in hualuxe["source_urls"]
    assert "熨燙兩件衣物" in hualuxe["project_highlights_zh"][2]
    assert "ironing for two garments" in hualuxe["project_highlights_en"][2]
    assert "2点までのアイロンがけ" in hualuxe["project_highlights_ja"][2]
    for lang in ("zh", "en", "ja"):
        highlights = " ".join(hualuxe[f"project_highlights_{lang}"])
        assert all(term in highlights for term in ("15:00", "12:00", "DIMSUM", "Mian+"))
    assert "https://www.fullon-hotels.com.tw/tw/news-detail/1022/" in hualuxe["source_urls"]
    centric = by_id["hyatt_centric_east_taipei"]
    assert centric["name_zh"] == "台北城東凱悅尚萃酒店"
    assert centric["planned_rooms"] == 200
    assert (centric["planned_room_size_min_sqm"], centric["planned_room_size_max_sqm"]) == (30, 120)
    assert "2027 年 2 月 15 日" in centric["expected_opening_zh"]
    for language in ("zh", "en", "ja"):
        highlights = centric[f"project_highlights_{language}"]
        assert len(highlights) == 15
        assert "81" in highlights[9]
        assert "120" in highlights[10] and "30" in highlights[10]
        assert "EV" in highlights[11] or language == "zh"
        assert "16" in highlights[5]
        assert "18" in highlights[6]
        assert all(term in highlights[4] for term in ("Alley Lounge & Bar", "06:30", "23:00"))
        assert all(term in highlights[12] for term in ("Trip.com", "Booking.com", "15:00", "12:00", "11:00"))
        assert "24" in highlights[7]
    assert "嬰兒床與加床" in centric["project_highlights_zh"][7]
    assert "subject to availability" in centric["project_highlights_en"][8]
    assert "シャワーチェア" in centric["project_highlights_ja"][8]
    assert "無障礙房型" in centric["project_highlights_zh"][6]
    assert "nearby providers" in centric["project_highlights_en"][5]
    assert "延後退房須提出申請" in centric["project_highlights_zh"][-3]
    assert "extra charge" in centric["project_highlights_en"][-3]
    assert "追加料金" in centric["project_highlights_ja"][-3]
    assert "入住日前至少 1 天" in centric["project_highlights_zh"][-2]
    assert "prepaid-offer policy" in centric["project_highlights_en"][-2]
    assert "selected rate" in centric["project_highlights_en"][-2]
    assert "事前払いプラン" in centric["project_highlights_ja"][-2]
    assert any("no complimentary shuttle" in note for note in hualuxe["project_highlights_en"])
    assert any("Parking location, fees, and access terms remain unverified." in note for note in hualuxe["project_highlights_en"])
    assert "餐廳另收 10%" in centric["project_highlights_zh"][-1]
    assert "lodging service charge remains unverified" in centric["project_highlights_en"][-1]
    assert "https://www.hyatt.com/hyatt-centric/en-US/tsact-hyatt-centric-east-taipei/policies" in centric["source_urls"]
    assert 'https://www.hyatt.com/hyatt-centric/en-US/tsact-hyatt-centric-east-taipei/dining' in centric["source_urls"]
    assert "https://www.hyatt.com/hyatt-centric/en-US/tsact-hyatt-centric-east-taipei/faqs" in centric["source_urls"]
    assert any(url.endswith("tsact-hyatt-centric-east-taipei/rooms") for url in centric["source_urls"])
    assert "https://www.hyatt.com/hyatt-centric/en-US/tsact-hyatt-centric-east-taipei/hotel-info" in centric["source_urls"]
    signia = by_id["signia_hilton_tainan"]
    assert signia["name_zh"] == "台南希爾頓世家酒店"
    assert signia["opening_status"] == "upcoming"
    assert signia["planned_rooms"] == 344
    assert "https://www.hilton.com/en/hotels/tnnsasa-signia-tainan/gallery/" in signia["source_urls"]
    assert "https://www.hilton.com/en-gb/hotels/tnnsasa-signia-tainan/hotel-info/" in signia["source_urls"]
    assert "two queen beds" in signia["project_highlights_en"][-2]
    assert "breakfast for a fee" in signia["project_highlights_en"][-1]
    assert "first hotel in Taiwan" in by_id["hualuxe_taipei"]["project_highlights_en"][-1]
    assert "2027 年 3 月" in signia["expected_opening_zh"]
    assert "Reservations are pending" in signia["expected_opening_en"]
    assert "Executive lounge" in signia["planned_facilities"]
    assert all(
        "16:00" in signia[f"project_highlights_{language}"][1]
        and "12:00" in signia[f"project_highlights_{language}"][1]
        for language in ("zh", "en", "ja")
    )
    assert "https://www.hilton.com/en/hotels/tnnsasa-signia-tainan/hotel-info/" in signia["source_urls"]
    four_seasons = by_id["four_seasons_taipei"]
    assert four_seasons["planned_rooms"] is None
    assert "2028" in four_seasons["expected_opening_zh"]
    assert "Executive club lounge" in four_seasons["planned_facilities"]
    for language in ("zh", "en", "ja"):
        highlights = four_seasons[f"project_highlights_{language}"]
        assert any("250" in note and "260" in note for note in highlights)
    for hotel_id, room_count, room_area in (
        ("park_hyatt_taipei", 178, 50),
        ("andaz_taipei", 243, 35),
    ):
        hotel = by_id[hotel_id]
        assert hotel["planned_rooms"] == room_count
        assert "https://www.theskytaipei.com/project" in hotel["source_urls"]
        assert "https://www.theskytaipei.com/designteam" in hotel["source_urls"]
        assert "https://www.marieclaire.com.tw/lifestyle/travel/96328" in hotel["source_urls"]
        for language in ("zh", "en", "ja"):
            assert "2027" in hotel[f"expected_opening_{language}"]
            assert "Urban Club" in hotel[f"project_highlights_{language}"][-1]
        for language in ("zh", "en", "ja"):
            assert any(
                all(str(value) in note for value in (2023, room_count, room_area))
                for note in hotel[f"project_highlights_{language}"]
            )
    jw_marriott = by_id["jw_marriott_taichung"]
    andaz_taichung = by_id["andaz_taichung"]
    kempinski = by_id["kempinski_taichung"]
    regency = by_id["hyatt_regency_kaohsiung"]
    assert "2026" not in jw_marriott["expected_opening_zh"]
    assert "2027" in andaz_taichung["expected_opening_zh"]
    assert jw_marriott["planned_rooms"] is None
    assert andaz_taichung["planned_rooms"] is None
    assert regency["planned_rooms"] is None
    assert regency["opening_status"] == "upcoming"
    assert "https://www.highwealth.com.tw/upload/stakeholder/infor/annual/Highwealth%202025%20Annual%20Report.pdf#page=143" in regency["source_urls"]
    for language in ("zh", "en", "ja"):
        assert "2025" in regency[f"project_highlights_{language}"][1]
        assert "2027" in regency[f"project_highlights_{language}"][1]
    assert kempinski["planned_rooms"] == 312
    assert "2027" in kempinski["expected_opening_zh"]
    assert "https://www.d-one.com.tw/html/progress.html" in kempinski["source_urls"]
    for language in ("zh", "en", "ja"):
        key = f"project_highlights_{language}"
        assert any("2027" in note for note in jw_marriott[key])
        assert any("354" in note and "250" in note for note in andaz_taichung[key])
        assert any("312" in note for note in kempinski[key])
        assert any("173" in note and "177" in note for note in regency[key])
    capella_kenting = by_id["capella_kenting"]
    assert capella_kenting["city"] == "Pingtung"
    assert capella_kenting["planned_rooms"] == 65
    assert capella_kenting["planned_room_size_min_sqm"] == 197
    assert "2029" in capella_kenting["expected_opening_zh"]
    assert "Private pool" in capella_kenting["planned_facilities"]
    assert len(capella_kenting["source_urls"]) >= 4
    ambassador_palace = by_id["ambassador_palace_hotel_taipei"]
    assert ambassador_palace["name_zh"] == "台北國賓皇宮酒店"
    assert ambassador_palace["district"] == "Zhongshan"
    assert ambassador_palace["planned_rooms"] == 106
    assert ambassador_palace["planned_room_size_min_sqm"] == 50
    assert ambassador_palace["planned_room_size_max_sqm"] == 240
    assert ambassador_palace["planned_restaurants_bars"] == 7
    assert ambassador_palace["planned_facilities"] == [
        "Guest-only lounge",
        "Swimming pool",
        "SPA",
        "Fitness gym",
        "Event space",
    ]
    assert "2028 年第 4 季" in ambassador_palace["expected_opening_zh"]
    assert "fourth-quarter 2028" in ambassador_palace["expected_opening_en"]
    assert "2028年第4四半期" in ambassador_palace["expected_opening_ja"]
    assert "six dining venues and a bakeshop" in ambassador_palace["project_highlights_en"][2]
    assert "a lounge reserved for hotel guests" in ambassador_palace["project_highlights_en"][3]
    assert len(ambassador_palace["project_highlights_zh"]) == 4
    assert "Palace Hotel" in ambassador_palace["project_highlights_zh"][0]
    assert "106" in ambassador_palace["project_highlights_zh"][1]
    assert "50–240㎡" in ambassador_palace["project_highlights_zh"][1]
    assert ambassador_palace["source_urls"][0].startswith(
        "https://www.palacehoteltokyo.com/"
    )
    assert all(hotel["source_urls"] for hotel in by_id.values())
    assert "upcoming_hotels.json" in html
    assert "hotelDisplayName" in html
    assert "opening_status==='upcoming'" in html
    assert "upcomingOnly:'尚未開幕'" in html
    assert "noUpcomingRates" in html
    assert "PROJECT_HIGHLIGHT_LABELS" in html
    assert "project_highlights_${lang}" in html
    assert "id='projectHighlights'" in html


def test_hotel_comparison_shows_compact_opening_years_and_sticky_headers():
    html = Path("public/hotels.html").read_text(encoding="utf-8")

    assert "openingYearLabel" in html
    assert "openingYearTitle" in html
    assert 'class="hotel-opening-line"' in html
    assert ".hotel-opening-line{display:block;max-width:100%" in html
    assert "text-overflow:ellipsis;white-space:nowrap" in html
    assert "#hotelComparison{position:relative;isolation:isolate;overflow:visible}" in html
    assert "#hotelComparison>table{border-collapse:separate;border-spacing:0}" in html
    assert "#hotelComparison thead th{position:sticky;top:0;z-index:20" in html
    assert "#hotelComparison thead th:first-child{left:0;z-index:21}" in html
    assert "status=upcoming?`<span class=\"status upcoming\">${T[lang].upcoming}</span>`" in html


def test_missing_room_area_is_not_treated_as_under_45_sqm():
    overview = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")
    metrics = Path("public/assets/js/metrics.js").read_text(encoding="utf-8")

    assert "const band=roomSizeBand" in overview
    assert "band=roomSizeBand" in history
    assert "value === null || value === undefined || value === ''" in metrics
    assert "size === null || size <= 0" in metrics
    assert "hasSize=Number.isFinite(size)&&size>0" in overview
    assert "band(Number(r.room_size_sqm))" not in overview
    assert "band(Number(r.room_size_sqm))" not in history


def test_history_loads_summary_first_and_month_details_on_demand():
    html = Path("public/history.html").read_text(encoding="utf-8")

    assert "./data/history_summary.json" in html
    assert "./data/rates/index.json" in html
    assert "indexedHistoryFiles(month,hotelId)" in html
    assert "Promise.all(batch.map" in html
    assert "loadJson(`./data/${path}`)" in html
    assert "./data/rates/${month}.json" not in html
    assert "./data/rates.json" not in html
    assert 'id="historyMonth"' in html
    assert 'id="loadMonth"' in html


def test_history_selector_includes_regent_from_ota_detail_index():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required to execute the dashboard JavaScript")
    data_root = Path("public/data")
    summary = json.loads((data_root / "history_summary.json").read_text(encoding="utf-8"))
    index = json.loads((data_root / "rates/index.json").read_text(encoding="utf-8"))
    hotels = json.loads((data_root / "hotels.json").read_text(encoding="utf-8"))["hotels"]
    html = Path("public/history.html").read_text(encoding="utf-8")
    helpers = html[html.index("function buildHistoryHotelOptions("):html.index("async function loadMonthlyDetails(")]
    locations = json.loads((data_root / "hotel_locations.json").read_text(encoding="utf-8"))["locations"]
    october = next(month for month in index["months"] if month["month"] == "2026-10")
    regent = next(hotel for hotel in october["hotels"] if hotel["hotel_id"] == "regent_taipei")
    data = json.dumps({
        "summary": [row for row in summary["daily"] if row["hotel_id"] not in {"regent_taipei", "caesar_park_taipei"}],
        "index": {"months": [{"month": "2026-10", "hotels": [regent]}, {"month": "2026-12", "hotels": []}]},
        "hotels": hotels,
        "locations": locations,
    })
    checks = r"""
const assert = require("node:assert/strict");
const esc = value => value;
const historyRateIndex = data.index;
const lang = "zh";
const T = {zh:{monthlyPeriods:"單月",annualPeriods:"年度彙整",noHistory:"尚無歷史房價"}};
function yearSelected(period){return /^\d{4}$/.test(period)}
const hotel = {value:"regent_taipei"};
const month = {value:"2026-12", innerHTML:""};
const document = {querySelector: selector => selector === "#hotel" ? hotel : month};
const options = buildHistoryHotelOptions(data.summary, data.index, data.hotels, data.locations);
const taipei = options.filter(row => row.city === "Taipei").map(row => row.hotel_id).sort();
assert.deepEqual(taipei, data.hotels.filter(row => row.city === "Taipei").map(row => row.id).sort());
const noRates = options.find(row => row.hotel_id === "caesar_park_taipei");
assert.equal(noRates.district, "Zhongzheng");
assert.equal(noRates.hasHistory, false);
const regent = options.filter(row => row.hotel_id === "regent_taipei");
assert.deepEqual(regent, [{
    hotel_id:"regent_taipei", hotel_name:"Regent Taipei", city:"Taipei", district:"Zhongshan", hasHistory:true,
}]);
assert.deepEqual(indexedHistoryFiles("2026-10", hotel.value), ["rates/2026-10/regent_taipei.json"]);
updateHistoryMonths();
assert.ok(month.innerHTML.includes('<option value="2026-10">2026-10</option>'));
assert.ok(month.innerHTML.includes('<option value="2026">2026</option>'));
assert.deepEqual(indexedHistoryFiles("2026", hotel.value), ["rates/2026-10/regent_taipei.json"]);
hotel.value = "caesar_park_taipei";
updateHistoryMonths();
assert.equal(month.disabled, true);
assert.equal(month.innerHTML, '<option value="">尚無歷史房價</option>');
hotel.value = "regent_taipei";
updateHistoryMonths();
assert.equal(month.disabled, false);
"""
    subprocess.run([node], input=helpers + "\nconst data = " + data + ";\n" + checks,
                   encoding="utf-8", check=True)


def test_home_loads_lightweight_payloads_before_details():
    html = Path("public/index.html").read_text(encoding="utf-8")

    assert "./data/latest_summary.json" in html
    assert "./data/latest_heatmap.json" in html
    assert "loadJson('./data/latest_details/index.json')" in html
    assert "Promise.all(paths.map" in html
    assert "./data/latest_details.json" not in html
    assert "./data/latest.json" not in html
    assert 'id="loadLatestDetails"' in html
    assert "IntersectionObserver" in html


def test_hotel_comparison_loads_selected_detail_partition():
    html = Path("public/hotels.html").read_text(encoding="utf-8")

    assert "loadJson('./data/latest_heatmap.json')" in html
    assert "loadJson('./data/latest_details/index.json')" in html
    assert "loadHotelRateDetails(hotelId)" in html
    assert "./data/latest_details.json" not in html


def test_hotel_detail_has_return_to_list_control():
    html = Path("public/hotels.html").read_text(encoding="utf-8")

    assert 'id="hotelComparison"' in html
    assert 'id="backToHotelList"' in html
    assert "backToList:'返回飯店一覽'" in html
    assert "scrollIntoView({behavior:'smooth',block:'start'})" in html


def test_all_primary_pages_link_to_hotel_profile_comparison():
    for path in ("public/index.html", "public/history.html", "public/hotels.html"):
        html = Path(path).read_text(encoding="utf-8")
        assert "飯店資料比較" in html
        assert "hotels.html" in html or path.endswith("hotels.html")


def test_missing_per_square_meter_values_never_render_or_export_as_zero():
    home = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")

    assert "money(Number(r.price_per_sqm))" not in home
    assert "r.price_per_sqm!=null&&Number.isFinite(unit)&&unit>0" in home
    assert "r.price_per_sqm!=null&&Number.isFinite(unit)&&unit>0" in history


def test_home_overview_stays_below_the_desktop_banner():
    html = Path("public/index.html").read_text(encoding="utf-8")

    assert ".theme-wsj main{margin:24px auto 60px}" in html
    assert "@media(max-width:760px){.theme-wsj main{margin-top:16px}}" in html


def test_both_dashboards_filter_and_export_rate_sources():
    home = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")

    for html in (home, history):
        assert 'id="source"' in html
        assert "row.source_platform||'official'" in html
        assert "if(source)rows=rows.filter(r=>sourceOf(r)===source)" in html
        assert "source_platform:document.querySelector('#source').value" in html
        assert "officialSource:'飯店官網'" in html
        assert "rakuten_travel:'Rakuten Travel'" in html

    assert history.count("if(source)rows=rows.filter(r=>sourceOf(r)===source)") == 1


def test_both_dashboards_default_to_all_visible_sources_and_remember_source_choice():
    home = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")

    for html in (home, history):
        assert "preferredSource=localStorage.getItem('hotel-rate-source')" in html
        assert "if(preferredSource===null)preferredSource=''" in html
        assert "localStorage.setItem('hotel-rate-source',preferredSource)" in html


def test_market_kpis_equal_weight_each_hotel():
    home = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")

    assert 'data-i18n="marketAverageRate">市場平均房價' in home
    assert "average(hotels.map(h=>h.avg).filter(Number.isFinite))" in home
    assert "median(hotels.map(h=>h.adr).filter(Number.isFinite))" in home
    assert "市場指標先按飯店計算再等權彙整" in home

    assert 'data-i18n="marketHistoryAverage">市場歷史平均房價' in history
    assert "hotelStats=hotels.map" in history
    assert "average(hotelStats.map(h=>h.average).filter(Number.isFinite))" in history
    assert "median(hotelStats.map(h=>h.median).filter(Number.isFinite))" in history
    assert "市場指標先按飯店計算再等權彙整" in history


def test_home_ota_freshness_is_calculated_per_provider():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required to execute the dashboard JavaScript")
    html = Path("public/index.html").read_text(encoding="utf-8")
    function = html.split("function latestOtaQuotesBySource(", 1)[1].split(
        "function renderCoverage()", 1
    )[0]
    checks = """
const assert = require('node:assert/strict');
const sourceOf = row => row.source_platform || 'official';
const row = (source_platform, queried_at) => ({source_platform, queried_at});
assert.deepEqual(latestOtaQuotesBySource([
    row('booking_com', '2026-10-14T20:02:50Z'),
    row('expedia_group', '2026-10-18T12:55:37Z'),
    row('booking_com', '2026-10-08T01:00:00Z'),
    row('expedia_group', null),
    row('official', '2026-12-03T21:53:59Z'),
]), [
    ['booking_com', Date.parse('2026-10-14T20:02:50Z')],
    ['expedia_group', Date.parse('2026-10-18T12:55:37Z')],
]);
assert.deepEqual(latestOtaQuotesBySource([row('booking_com', 'invalid')]), []);
"""
    subprocess.run(
        [node], input="function latestOtaQuotesBySource(" + function + checks,
        encoding="utf-8", check=True,
    )


def test_history_renders_verified_parity_archive_without_loading_monthly_rates():
    html = Path("public/history.html").read_text(encoding="utf-8")
    assert 'id="historicalParity"' in html
    assert "summary.rate_parity||[]" in html
    assert "if(event.target.open)loadHistoricalParity()" in html
    render = html.split("function historicalParityRow(", 1)[1].split(
        "function renderHistoricalParity()", 1
    )[0]
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required to execute the dashboard JavaScript")
    checks = """
const assert = require('node:assert/strict');
const fs = require('node:fs');
const lang = 'en', locale = {en:'en-US'};
const T = {en:{parityBreakfast:'Breakfast included',parityRoomOnly:'Room only'}};
const data = JSON.parse(fs.readFileSync('public/data/latest_summary.json','utf8'));
const dimension = JSON.parse(fs.readFileSync('public/data/room_type_dimension.json','utf8'));
const rooms = new Map(dimension.room_types.map(room=>[room.stable_room_type_id,room]));
const hotelName = (id, label) => label;
const sourceName = id => id;
const money = n => 'USD ' + (n * 0.03).toFixed(2);
const esc = s => String(s).replaceAll('<','&lt;');
const pair = data.rate_parity[0];
const html = historicalParityRow(pair, rooms, new Map([[pair.hotel_id,'<Hotel>']]));
for(const value of [pair.check_in,pair.check_out,pair.occupancy,pair.size_band,pair.ota_source]){
  assert.ok(html.includes(value));
}
assert.ok(html.includes(rooms.get(pair.stable_room_type_id).name_en));
assert.ok(html.includes('&lt;Hotel>'));
assert.ok(html.includes(money(pair.official_median_twd)));
assert.ok(html.includes(money(pair.ota_median_twd)));
assert.ok(html.includes(new Date(pair.official_queried_at).toLocaleString('en-US',{timeZone:'Asia/Taipei',year:'numeric',month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'})));
"""
    subprocess.run(
        [node], input="function historicalParityRow(" + render + checks,
        encoding="utf-8", check=True,
    )


def test_home_has_official_vs_ota_rate_gap_comparison():
    html = Path("public/index.html").read_text(encoding="utf-8")

    assert 'id="sourceComparison"' in html
    assert 'data-i18n="sourceCompare">官網與 OTA 價差' in html
    assert "function renderSourceComparison()" in html
    assert "const source=sourceOf(row)" in html
    assert "comparison_group_id||row.comparison_key" in html
    assert "條件完全一致" in html
    assert "renderSourceComparison();" in html


def test_home_rate_parity_uses_only_pairs_in_the_same_query_window():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required to execute the dashboard JavaScript")
    html = Path("public/index.html").read_text(encoding="utf-8")
    pair_function = html.split("function latestComparisonPair(", 1)[1].split(
        "function renderSourceComparison()", 1
    )[0]
    checks = """
const assert = require('node:assert/strict');
const hour = 60 * 60 * 1000;
const median = values => (Math.min(...values) + Math.max(...values)) / 2;
const official = new Map([[0, [800, 1200]], [100 * hour, [2000]]]);
const ota = new Map([[24 * hour, [900]], [130 * hour, [300]]]);
assert.deepEqual(latestComparisonPair(official, ota),
    {officialTime: 0, otaTime: 24 * hour, official: 1000, ota: 900});
assert.equal(latestComparisonPair(official, new Map([[25 * hour, [900]]])), null);
assert.equal(latestComparisonPair(new Map(), ota), null);
assert.equal(latestComparisonPair(official, new Map([[99 * hour, [1900]]])).official, 2000);
"""
    subprocess.run(
        [node], input="function latestComparisonPair(" + pair_function + checks,
        encoding="utf-8", check=True,
    )


def test_home_shows_sanitized_adapter_health_summary():
    html = Path("public/index.html").read_text(encoding="utf-8")

    assert "./data/adapter_health.json" in html
    assert "collectionHealth" in html
    assert "每日查價，36 小時內成功" in html
    assert "Daily checks successful within 36 hours" in html
    assert "毎日取得・36時間以内に成功" in html
    assert "scheduled=catalog.filter(h=>h.enabled" in html
    assert "scheduledFresh.length}/${scheduled.length}" in html
    assert "每日查價逾期明細" in html
    assert "冷卻中" in html


def test_home_coverage_distinguishes_catalog_quote_counts_and_freshness():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required to execute the dashboard JavaScript")
    html = Path("public/index.html").read_text(encoding="utf-8")
    functions = html.split("function latestOtaQuotesBySource(", 1)[1].split(
        "function renderWarehouseQuality()", 1
    )[0]
    detail = Path("public/hotels.html").read_text(encoding="utf-8")
    functions += "function officialCollectionState(" + detail.split(
        "function officialCollectionState(", 1
    )[1].split("function renderOfficialCollection(", 1)[0]
    checks = """
const assert = require('node:assert/strict');
const block = {};
const document = {querySelector: () => block};
const locale = {zh:'zh-TW',en:'en-US',ja:'ja-JP'};
const esc = String, sourceName = String, cityName = String, qualityBadge = () => '';
const hotelName = id => id;
const sourceOf = row => row.source_platform || 'official';
Date.now = () => Date.parse('2026-12-14T02:00:00Z');
const catalog = [
    {id:'fresh', enabled:true}, {id:'old', enabled:true}, {id:'unpriced'},
    {id:'unknown'}, {id:'future'},
];
const collectionHealth = [{hotel_id:'fresh', last_success_at:'2026-12-13T23:15:00Z'}];
const latestRows = [
    {hotel_id:'fresh', queried_at:'invalid'},
    {hotel_id:'fresh', queried_at:'2026-12-13T23:15:00Z'},
    {hotel_id:'old', queried_at:'2026-10-13T03:53:00Z'},
    {hotel_id:'old', source_platform:'booking_com', queried_at:'2026-10-14T20:02:50Z'},
    {hotel_id:'unknown', queried_at:'invalid'},
    {hotel_id:'future', queried_at:'2027-01-01T00:00:00Z'},
];
let lang = 'zh';
renderCoverage();
assert.match(block.innerHTML, /<strong>5<.strong> 家登記飯店/);
assert.match(block.innerHTML, /<strong>4<.strong> 家有公開房價/);
assert.match(block.innerHTML, /<strong>1<.strong> 家目前無公開房價/);
assert.match(block.innerHTML, /<strong>1<.strong> 家在最近 36 小時有查價紀錄.*2026.12.14/);
assert.match(block.innerHTML, /booking_com.*已超過 36 小時/);
assert.match(block.innerHTML, /<strong>1.2<.strong> 每日查價，36 小時內成功/);
assert.match(block.innerHTML, /freshness-fresh[^<]*>最新 · 最近查價/);
assert.match(block.innerHTML, /freshness-stale[^<]*>已超過 72 小時 · 最近查價/);
assert.match(block.innerHTML, /unknown<.strong>.*查價時間未提供/);
assert.match(block.innerHTML, /future<.strong>.*查價時間未提供/);
lang = 'en';
renderCoverage();
assert.match(block.innerHTML, /4<.strong> hotels with published rates/);
lang = 'ja';
renderCoverage();
assert.match(block.innerHTML, /4<.strong> 軒の料金を掲載/);
lang = 'zh';
catalog.push({id:'weekly', enabled:true, collection_frequency:'weekly'},
             {id:'late', enabled:true}, {id:'invalid', enabled:true});
collectionHealth.push(
  {hotel_id:'weekly', last_success_at:'2026-12-07T02:00:00Z'},
  {hotel_id:'old', last_success_at:'2026-12-11T02:00:00Z'},
  {hotel_id:'late', last_success_at:'2026-12-11T01:59:59Z', cooldown_until:'2026-12-15T00:00:00Z'},
  {hotel_id:'invalid', last_success_at:'2026-12-15T00:00:00Z'});
latestRows.push({hotel_id:'late', source_platform:'booking_com', queried_at:'2026-12-14T01:59:00Z'});
renderCoverage();
assert.match(block.innerHTML, /1.4<.strong> 每日查價，36 小時內成功/);
assert.match(block.innerHTML, /1<.strong> 家介於 36 至 72 小時/);
assert.match(block.innerHTML, /1<.strong> 家超過 72 小時 .冷卻中 1./);
assert.match(block.innerHTML, /1<.strong> 無有效成功時間/);
assert.match(block.innerHTML, /1.1<.strong> 每週查價，7 天內成功/);
assert.match(block.innerHTML, /<li>late · 最近成功 .*冷卻至 .*<.li>/);
assert.doesNotMatch(block.innerHTML, /<li>weekly/);
catalog.push({id:'otaOnly'}, {id:'boundary'});
latestRows.push(
  {hotel_id:'otaOnly',source_platform:'booking_com',queried_at:'2026-12-11T01:59:59Z'},
  {hotel_id:'otaOnly',source_platform:'booking_com',queried_at:'2026-12-11T01:00:00Z'},
  {hotel_id:'boundary',queried_at:'2026-12-11T02:00:00Z'});
renderCoverage();
const stale=block.innerHTML.split('class="stale-quotes"')[1].split('</details>')[0];
assert.ok(stale.includes('最近一筆公開房價已逾 72 小時 (2/7)'));
assert.ok(stale.includes('每日查價 (1)') && stale.includes('未啟用自動查價 (1)'));
assert.ok(stale.includes('old · booking_com') && stale.includes('otaOnly · booking_com'));
assert.doesNotMatch(stale,/boundary|future|unknown|late ·/);
lang='en'; renderCoverage();
assert.ok(block.innerHTML.includes('Automated collection off (1)'));
lang='ja'; renderCoverage();
assert.ok(block.innerHTML.includes('自動取得なし (1)'));
// A later unsuccessful request must not erase a valid recent quote.
Object.assign(collectionHealth[0], {last_status:'failed',last_attempt_at:'2026-12-14T01:58:00Z'});
Object.assign(collectionHealth.find(h=>h.hotel_id==='weekly'),
  {last_status:'empty',last_attempt_at:'2026-12-14T01:59:00Z'});
collectionHealth.push(
  {hotel_id:'otaOnly', last_status:'blocked',last_attempt_at:'2026-12-14T01:00:00Z'},
  {hotel_id:'invalid', last_status:'failed',last_attempt_at:'2027-01-01T00:00:00Z'});
Object.assign(collectionHealth.find(h=>h.hotel_id==='late'),
  {last_status:'blocked',last_attempt_at:'2026-12-14T00:01:00Z'});
lang='zh'; renderCoverage();
const attempts=block.innerHTML.split('class="collection-attempts"')[1].split('</details>')[0];
assert.ok(attempts.includes('最近一次官網查價未取得報價 (3)'));
assert.match(attempts,/weekly<.strong> · 未回傳報價.*fresh<.strong> · 查價失敗.*最近成功 2026.*late<.strong> · 來源限制.*冷卻至/);
assert.doesNotMatch(attempts,/otaOnly|invalid|NaN/);
assert.match(block.innerHTML,/1.4<.strong> 每日查價，36 小時內成功/);
lang='en'; renderCoverage();
assert.ok(block.innerHTML.includes('No quote returned'));
lang='ja'; renderCoverage();
assert.ok(block.innerHTML.includes('アクセス制限'));
// Both pages use an inclusive cutoff, independent of the browser time zone.
lang='zh';
for (const [id,hours] of [['weekly',168],['fresh',36]]) {
  const hotel=catalog.find(h=>h.id===id);
  const record=collectionHealth.find(h=>h.hotel_id===id);
  for (const extra of [0,1]) {
    record.last_success_at=new Date(Date.now()-hours*3600000-extra).toISOString();
    renderCoverage();
    const expected=extra===0?'fresh':'stale';
    assert.equal(officialCollectionState(hotel,record,Date.now()).freshness,expected);
    const label=id==='weekly'?'每週查價，7 天內成功':'每日查價，36 小時內成功';
    const denominator=id==='weekly'?1:4;
    assert.ok(block.innerHTML.includes(`<strong>${1-extra}/${denominator}</strong> ${label}`));
  }
}
"""
    subprocess.run(
        [node], input="function latestOtaQuotesBySource(" + functions + checks,
        encoding="utf-8", check=True,
    )


def test_room_size_options_show_unique_room_type_counts_for_current_scope():
    home = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")

    for html in (home, history):
        assert "function updateSizeOptions" in html
        assert "const key=`${r.hotel_id}|${r.room_type_code||r.room_type_name}|${size}`" in html
        assert "counts[band(size)]++" in html
        assert "suffix(total)" in html
        assert "updateSizeOptions" in html


def test_hotel_profiles_show_room_name_and_distinct_area_spec_counts():
    profiles = Path("public/hotels.html").read_text(encoding="utf-8")

    assert "房型名稱數／面積規格數" in profiles
    assert "Room names / size specs" in profiles
    assert "客室名数／面積規格数" in profiles
    assert "function roomAreaSpecKey(room)" in profiles
    assert "new Set(rooms.map(roomAreaSpecKey).filter(Boolean)).size" in profiles
    assert 'class="room-count-pair"' in profiles
    assert 'value="areaSpecs"' in profiles
    assert "key==='areaSpecs'?a.areaSpecs" in profiles
    assert "!Number.isFinite(min)||min<=0" in profiles


def test_room_names_are_localized_and_profile_snapshots_show_source_date():
    home = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")
    profiles = Path("public/hotels.html").read_text(encoding="utf-8")

    for html in (home, history):
        assert "function roomName(row)" in html
        assert "room_type_name_en" in html
        assert "roomName(r)" in html

    assert "room_snapshot" in profiles
    assert "roomLabel(room)" in profiles
    assert "roomSnapshot:'房型資料快照'" in profiles
    assert "snapshot.observed_at" in profiles
    assert "snapshot.source_url" in profiles


def test_hotel_map_covers_catalog_and_taipei_districts():
    catalog = json.loads(Path("public/data/hotels.json").read_text(encoding="utf-8"))["hotels"]
    location_data = json.loads(
        Path("public/data/hotel_locations.json").read_text(encoding="utf-8")
    )
    locations = location_data["locations"]

    assert len(catalog) == 81
    assert len(locations) == len(catalog)
    assert {row["hotel_id"] for row in locations} == {row["id"] for row in catalog}
    assert all(21.5 <= row["latitude"] <= 26.5 for row in locations)
    assert all(118 <= row["longitude"] <= 123 for row in locations)
    assert sum(row["city"] == "Taipei" for row in locations) == sum(
        row["city"] == "Taipei" for row in catalog
    )
    tracked = {row["id"] for row in catalog if row.get("enabled")}
    assert {row["hotel_id"] for row in locations if row["daily_tracked"]} == tracked
    assert all(row["district"] for row in locations if row["city"] == "Taipei")
    caesar = next(row for row in locations if row["hotel_id"] == "caesar_park_taipei")
    assert caesar["district"] == "Zhongzheng"
    assert caesar["lifecycle_status"] == "operating_redevelopment_planned"
    assert caesar["daily_tracked"] is False


def test_hotel_map_is_linked_and_localized_across_static_pages():
    map_html = Path("public/map.html").read_text(encoding="utf-8")

    for page in ("index.html", "history.html", "hotels.html"):
        html = Path("public", page).read_text(encoding="utf-8")
        assert 'href="./map.html"' in html
        assert 'data-i18n="mapPage"' in html

    assert "./assets/vendor/leaflet/leaflet.css" in map_html
    assert "./assets/vendor/leaflet/leaflet.js" in map_html
    assert "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" in map_html
    assert "./data/hotel_locations.json" in map_html
    assert "./data/hotel_names_zh.json" in map_html
    assert "hotelNamesZh[row.hotel_id]||row.name_zh||row.name_en" in map_html
    assert "hotelNamesZh=nameData.names||{}" in map_html
    assert "./data/history_summary.json" in map_html
    assert "taipeiView:'台北行政區地圖'" in map_html
    assert "taipeiView:'Taipei district map'" in map_html
    assert "taipeiView:'台北市行政区マップ'" in map_html
    assert "DISTRICT_COLORS" in map_html
    assert "hotel-lang" in map_html
    assert "hotel-currency" in map_html
    assert "operating_redevelopment_planned" in map_html
    assert "營運中・重建規劃中" in map_html


def test_primary_pages_share_one_desktop_shell():
    shell = Path("public/assets/css/shell.css").read_text(encoding="utf-8")

    for page in ("index.html", "history.html", "hotels.html", "map.html"):
        html = Path("public", page).read_text(encoding="utf-8")
        assert './assets/css/shell.css' in html

    assert "html{overflow-y:scroll}" in shell
    assert "max-width:1240px!important" in shell
    assert "min-height:76px" in shell


def test_hotel_map_includes_upcoming_properties_without_rate_history():
    map_html = Path("public/map.html").read_text(encoding="utf-8")
    upcoming = json.loads(
        Path("public/data/upcoming_hotels.json").read_text(encoding="utf-8")
    )["hotels"]
    locations = json.loads(
        Path("public/data/upcoming_hotel_locations.json").read_text(encoding="utf-8")
    )["locations"]

    assert len(locations) == len(upcoming)
    assert {row["hotel_id"] for row in locations} == {row["id"] for row in upcoming}
    assert all(21.5 <= row["latitude"] <= 26.5 for row in locations)
    assert all(118 <= row["longitude"] <= 123 for row in locations)
    projects = {hotel["id"]: hotel for hotel in upcoming}
    points = {point["hotel_id"]: point for point in locations}
    sheraton_point = points["sheraton_new_taipei_xinzhuang"]
    assert (sheraton_point["latitude"], sheraton_point["longitude"]) == (25.05899894, 121.4588415)
    assert sheraton_point["accuracy"] == "address_point"
    assert sheraton_point["coordinate_source_url"] == "https://www.google.com/maps/search/?api=1&query=25.05899894%2C121.4588415"
    signia_point = points["signia_hilton_tainan"]
    assert signia_point["accuracy"] == "project_site"
    assert (signia_point["latitude"], signia_point["longitude"]) == (22.9879, 120.19793)
    assert signia_point["coordinate_source_url"] == "https://mapcarta.com/32112000"
    assert points["portrait_taipei"]["accuracy"] == "nearby_landmark_approximation"
    assert points["voco_taipei_shihlin"]["accuracy"] == "nearby_station_approximation"
    shilin_express = points["holiday_inn_express_taipei_shihlin"]
    assert shilin_express["accuracy"] == "nearby_station_approximation"
    assert shilin_express["coordinate_source_url"] == points["voco_taipei_shihlin"]["coordinate_source_url"]
    assert points["hualuxe_taipei"]["accuracy"] == "nearby_station_approximation"
    assert "約略位置" in projects["hualuxe_taipei"]["project_highlights_zh"][0]
    source = "https://www.hyatt.com/development/explore-hotels/map"
    for hotel_id, city, coordinates in (
        ("hyatt_house_kaohsiung_chengqing_lake", "Kaohsiung", (22.658529, 120.363972)),
        ("caption_by_hyatt_tainan_city_center", "Tainan", (22.991784, 120.188795)),
    ):
        hotel, point = projects[hotel_id], points[hotel_id]
        assert hotel["city"] == city
        assert hotel["opening_status"] == "upcoming"
        assert hotel["planned_rooms"] is None
        assert source in hotel["source_urls"]
        assert point["coordinate_source_url"] == source
        assert (point["latitude"], point["longitude"]) == coordinates
    caption_id = "caption_by_hyatt_tainan_city_center"
    assert points[caption_id]["accuracy"] == "announced_area_approximation"
    assert "possible location" in projects[caption_id]["project_highlights_en"][0]
    house = projects["hyatt_house_kaohsiung_chengqing_lake"]
    assert "2032 as the district" in house["project_highlights_en"][0]
    assert "2032" not in house["expected_opening_en"]
    assert "./data/upcoming_hotels.json" in map_html
    assert "./data/upcoming_hotel_locations.json" in map_html
    assert "opening_status==='upcoming'" in map_html
    assert 'value="upcoming"' in map_html
    assert "upcoming-key" in map_html


def test_home_a4_briefing_export_is_print_only_and_localized():
    shell = Path("public/assets/css/shell.css").read_text(encoding="utf-8")
    charts = Path("public/assets/js/charts.js").read_text(encoding="utf-8")
    script = Path("public/assets/js/print-report.js").read_text(encoding="utf-8")

    assert 'import "./print-report.js"' in charts
    assert "@page a4Briefing{size:A4 landscape" in shell
    assert "body.a4-briefing-print>*:not(#a4BriefingPrint)" in shell
    assert "page:a4Briefing" in shell
    assert 'window.addEventListener("beforeprint",buildBriefing)' not in script
    assert "匯出 A4 簡報 PDF" in script
    assert "Export A4 Briefing PDF" in script
    assert "A4 PDFを出力" in script
    assert "window.print()" in script
    assert ".slice(4)" in script
    assert 'document.querySelector(".export-controls")' in script
    assert "cloneSection('h2[data-i18n=\"trend\"]','.chart-panel')" in script
    assert "cloneSection('h2[data-i18n=\"heatmapTitle\"]','#priceHeatmap')" in script
    assert "requestAnimationFrame(()=>requestAnimationFrame(()=>window.print()))" in script
    assert 'button.dataset.printBound==="true"' in script
    assert 'button.dataset.printBound="true"' in script
    assert 'document.title=`${reportTitle} - ${reportDate}`' in script
    assert "document.title=previousDocumentTitle" in script
    assert 'button.setAttribute("aria-label",labels.button)' in script
    assert "button.title=hint" in script
    assert "function buildQualitySummary(labels)" in script
    assert "buildQualitySummary(labels)" in script
    assert "Strict metadata 完整" in script
    assert "Strict metadata ready" in script
    assert "Strict metadata 完備" in script
    assert "最新缺口皆已審查" in script
    assert "All latest gaps are reviewed" in script
    assert "最新の欠損はすべて確認済み" in script
    assert "strictLatestRows" in script
    assert "reviewRegistry" in script
    assert "reviewStale" in script
    assert "actionableCount" in script
    assert "print-report-quality-grid" in shell
    assert "print-report-quality-scope" in shell
    assert "print-report-filter-grid" in shell
    assert "grid-template-columns:repeat(4,minmax(0,1fr))" in shell
    assert "min-width:0" in shell
    assert 'document.querySelector("#warehouseQuality,#historyWarehouseQuality")' in script
    assert 'data.qualityScope==="warehouse_all_history"' in script
    assert "全歷史倉庫快照；不是目前篩選結果。" in script
    assert "All-history warehouse snapshot; not the current filtered result." in script
    assert "全履歴ウェアハウスのスナップショットです。" in script
    assert 'cloneForPrint(document.querySelector("#weeklyDigest:not([hidden])")' in script
    assert "historyHint" in script
    assert "function buildFilterSummary(labels,isHistory)" in script
    assert 'selectedOptionText("historyMonth",labels.all)' in script
    assert 'selectedOptionText("plan",labels.all)' in script
    assert 'selectedOptionText("city",labels.all)' in script
    assert 'selectedOptionText("metricMode",labels.all)' in script
    assert "目前報表篩選範圍" in script
    assert "Current report filters" in script
    assert "現在のレポート絞り込み範囲" in script
    assert 'all:"全部"' in script
    assert 'all:"All"' in script
    assert 'all:"すべて"' in script
    assert "grid-template-columns:repeat(4,minmax(0,1fr))" in shell
    assert "overflow-wrap:anywhere" in shell
    assert "button:not(.heatmap-cell)" in shell
    assert "#a4BriefingPrint .heatmap-cell{display:block!important" in shell
    assert "#a4BriefingPrint .price-heatmap-table{width:100%!important;min-width:0!important" in shell


def test_home_future_price_charts_use_taipei_stay_date():
    html = Path("public/index.html").read_text(encoding="utf-8")
    helper = html.split("function upcomingStayRows(", 1)[1].split("function render(){", 1)[0]
    assert "renderInteractiveChart(upcomingRows)" in html
    assert "renderHeatmap(upcomingRows)" in html
    assert "updateLatestExportScope(rows)" in html

    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required to execute the dashboard JavaScript")

    checks = """
const assert = require('node:assert/strict');
const rows = [
  {check_in: '2026-12-03', source_platform: 'expedia_group'},
  {check_in: '2026-12-04', source_platform: 'official'},
  {check_in: '2026-12-05', source_platform: 'expedia_group'},
  {check_in: 'unknown'}
];
assert.deepEqual(upcomingStayRows(rows, new Date('2026-12-03T15:59:59Z')), rows.slice(0, 3));
assert.deepEqual(upcomingStayRows(rows, new Date('2026-12-03T16:00:00Z')), rows.slice(1, 3));
assert.equal(rows.length, 4);
const sourceOf=row=>row.source_platform||'official';
const now=new Date('2026-12-05T12:00:00Z');
const boundary={check_in:'2026-12-06',queried_at:'2026-12-04T00:00:00Z',source_platform:'official'};
const sample=[boundary, {...boundary,source_platform:'booking_com'},
  {...boundary,queried_at:'2026-12-03T23:59:59Z'}, {...boundary,check_in:'2026-12-04'},
  {...boundary,queried_at:'2026-12-06T00:00:00Z'}];
assert.deepEqual(freshOfficialRows(upcomingStayRows(sample,now),now),[boundary]);
const hotelName=id=>id;
const stay={hotel_id:'a',nightly_adr_twd:6000,total_twd:12000,nights:2};
const [stats]=hotelStatistics([stay],[stay]);
assert.deepEqual([stats.avg,stats.adr,stats.core],[6000,6000,6000]);
"""
    metrics = Path("public/assets/js/metrics.js").read_text(encoding="utf-8")
    helpers = metrics.split("export function roomSizeBand", 1)[0].replace("export function", "function")
    subprocess.run(
        [node], input=helpers + "function upcomingStayRows(" + helper + checks,
        encoding="utf-8", check=True,
    )


def test_home_price_heatmap_is_interactive_and_mobile_scrollable():
    html = Path("public/index.html").read_text(encoding="utf-8")
    charts = Path("public/assets/js/charts.js").read_text(encoding="utf-8")

    assert 'id="priceHeatmap"' in html
    assert "renderPriceHeatmap" in html
    assert ".price-heatmap-scroll{overflow-x:auto}" in html
    assert "export function renderPriceHeatmap" in charts
    assert "data-tooltip" in charts
    assert "roomCountLabel" in charts
    assert "onSelect({ hotelId:" in charts
    assert "Math.round(120 * (1 - ratio))" in charts
    assert 'id="clearHeatmapSelection"' in html
    assert "function clearHeatmapSelection" in html
    assert "heatmapDrilldownActive=false" in html
    assert "heatmapDrilldownSnapshot={hotel:hotel.value,lead:lead.value}" in html
    assert "hotel.value=snapshot?.hotel??''" in html
    assert "function resetHeatmapDrilldown" in html
    assert "返回完整熱力圖" in html


def test_primary_pages_show_deployment_meta_and_simple_view_counter():
    analytics = json.loads(
        Path("public/data/analytics.json").read_text(encoding="utf-8")
    )
    script = Path("public/assets/js/site-meta.js").read_text(encoding="utf-8")

    for page in ("index.html", "history.html", "hotels.html", "map.html"):
        html = Path("public", page).read_text(encoding="utf-8")
        assert './assets/js/site-meta.js' in html

    assert analytics["provider"] == "librecounter"
    assert analytics["enabled"] is True
    assert analytics["site"] == "aphtkc.github.io"
    assert "https://librecounter.org/counter.svg" in script
    assert "image.referrerPolicy='unsafe-url'" in script
    assert "site-counter-label" in script
    assert "new MutationObserver" in script
    assert "if(!node.isConnected)footer.appendChild(node)" in script
    assert "localStorage" not in script
    assert "版本" in script and "Version" in script and "バージョン" in script


def test_home_loads_daily_market_digest_and_quality_warnings():
    home = Path("public/index.html").read_text(encoding="utf-8")
    hotels = Path("public/hotels.html").read_text(encoding="utf-8")

    assert "./data/digest.json" in home
    assert "marketInsights" in home
    assert "今日市場動態摘要" in home
    assert "healthData.data_quality?.hotels" in home
    assert "qualityBadge" in home
    assert "healthData.data_quality?.hotels" in hotels
    assert "qualityBadge" in hotels
    assert "資料核實中" in home and "資料核實中" in hotels


def test_home_prioritizes_rate_charts_before_comparison_and_quality():
    home = Path("public/index.html").read_text(encoding="utf-8")
    main = home.split("<main>", 1)[1].split("</main>", 1)[0]
    markers = (
        'id="average"',
        'id="chart"',
        'id="priceHeatmap"',
        'id="comparison"',
        'id="rateDetails"',
        'id="coverage"',
        'id="warehouseQuality"',
        '<footer class="source-note"',
    )
    positions = [main.index(marker) for marker in markers]

    assert positions == sorted(positions)
    assert "document.querySelector('.metrics')?.before(block)" in home


def test_home_exposes_reproducible_comparability_quality():
    home = Path("public/index.html").read_text(encoding="utf-8")

    assert "./data/warehouse_quality.json" in home
    assert 'id="warehouseQuality"' in home
    assert "function renderWarehouseQuality()" in home
    assert "known_room_size_ratio" in home
    assert "known_tax_ratio" in home
    assert "known_cancellation_class_ratio" in home
    assert "known_cancellation_deadline_ratio" in home
    assert "known_cancellation_schedule_ratio" in home
    assert "分段取消規則" in home
    assert "未知欄位不以估算補值" in home
    assert "unknown fields are never filled with estimates" in home
    assert "未確認項目を推定値で補完しません" in home
    assert "依來源關鍵欄位完整率" in home
    assert "Key-field coverage by source" in home
    assert "ソース別の主要項目確認率" in home
    assert "warehouseQuality.sources" in home
    assert "known_tax_rows" in home
    assert "known_cancellation_class_rows" in home
    assert "known_cancellation_deadline_rows" in home
    assert "strict_metadata_ready_rows" in home
    assert "strict_metadata_ready_ratio" in home
    assert "strict_metadata_missing_fields" in home
    assert "sourceCoverage=item=>Number(item.strict_metadata_ready_ratio)" in home
    assert "Strict metadata 完整" in home
    assert "Strict metadata ready" in home
    assert "主要缺口" in home and "Top gaps" in home and "主な欠損" in home
    assert "breakfast_included:'早餐'" in home
    assert "occupancy:'入住人數'" in home
    assert "warehouse-quality-source-list" in home
    assert "warehouse-quality-source-metrics" in home
    assert "warehouse-quality-source-gap" in home
    assert "actionable_latest_strict_metadata_gaps" in home
    assert "最新批次可行動 Strict metadata 缺口" in home
    assert "Latest actionable strict metadata gaps" in home
    assert "最新バッチの対応可能な Strict metadata 欠損" in home
    assert "warehouse-quality-priority-list" in home
    assert "strict_metadata_review_coverage" in home
    assert "reviewed_strict_metadata_gaps" in home
    assert "已審查排除" in home
    assert "Excluded after review" in home
    assert "確認後に除外" in home
    assert "需重新核實" in home
    assert "Need re-verification" in home
    assert "再確認が必要" in home
    assert "warehouse-quality-review-stale" in home
    assert "warehouse-quality-zero" in home
    assert "最新缺口皆已審查" in home
    assert "All latest gaps reviewed" in home
    assert "最新の欠損はすべて確認済み" in home
    assert "function exportQualitySummary()" in home
    assert "strict_metadata:exportQualitySummary()" in home
    assert "latest_strict_metadata_ready_rows" in home
    assert "actionable_latest_strict_metadata_gaps" in home
    for column in (
        "room_type_code",
        "stable_room_type_id",
        "tax_inclusion",
        "cancellation_policy",
        "cancellation_class",
        "cancellation_deadline",
        "comparison_status",
        "strict_parity_eligible",
        "comparison_key",
        "run_id",
        "source_url",
    ):
        assert f"'{column}'" in home


def test_frontend_adr_paths_prefer_nightly_normalized_values():
    home = Path("public/index.html").read_text(encoding="utf-8")
    history = Path("public/history.html").read_text(encoding="utf-8")
    hotels = Path("public/hotels.html").read_text(encoding="utf-8")
    charts = Path("public/assets/js/charts.js").read_text(encoding="utf-8")

    assert "r.nightly_adr_twd??r.total_twd" in home
    assert "hotelStatistics(marketRows," in home
    assert "hotelStatistics(rows,coreRows)" in home
    assert "display_nightly_adr" in home
    assert "r.nightly_adr_twd??r.total_twd" in history
    assert "'nightly_adr_twd'" in history
    assert "rate.nightly_adr_twd??rate.total_twd" in hotels
    assert "row.nightly_adr_twd ?? row.total_twd" in charts


def test_hotel_comparison_shows_brand_positioning_and_loyalty_programs():
    html = Path("public/hotels.html").read_text(encoding="utf-8")
    data = json.loads(
        Path("public/data/hotel_affiliations.json").read_text(encoding="utf-8")
    )
    affiliations = {row["hotel_id"]: row for row in data["affiliations"]}

    assert len(affiliations) >= 20
    assert affiliations["kimpton_da_an"]["loyalty_program"] == "IHG One Rewards"
    assert affiliations["intercontinental_taipei"]["loyalty_program"] == "IHG One Rewards"
    assert "台北大巨蛋" in affiliations["intercontinental_taipei"]["positioning_zh"]
    assert "生活風格" in affiliations["kimpton_da_an"]["positioning_zh"]
    assert affiliations["hotel_proverbs_taipei"]["loyalty_program"] == "Marriott Bonvoy"
    assert "Design Hotels" in affiliations["hotel_proverbs_taipei"]["brand"]
    assert affiliations["palais_de_chine"]["loyalty_program"] == "I Prefer Hotel Rewards"
    assert "L.V.X." in affiliations["palais_de_chine"]["brand"]
    assert affiliations["hotel_resonance_taipei"]["loyalty_program"] == "Hilton Honors"
    assert affiliations["hilton_taipei_sinban"]["loyalty_program"] == "Hilton Honors"
    assert affiliations["hilton_taipei_sinban"]["brand"] == "Hilton Hotels & Resorts"
    assert affiliations["caesar_park_banqiao"]["loyalty_program"] == "凱撒 VIP"
    assert affiliations["caesar_park_banqiao"]["brand"] == "Caesar Park Hotels & Resorts"
    assert affiliations["caesar_park_taipei"]["loyalty_program"] == "凱撒 VIP"
    assert affiliations["caesar_park_taipei"]["brand"] == "Caesar Park Hotels & Resorts"
    assert affiliations["fleur_de_chine"]["loyalty_program"] == "雲品假期常客回饋計畫"
    assert affiliations["fleur_de_chine"]["network"] == "LDC Hotels & Resorts"
    assert affiliations["silks_place_yilan"]["loyalty_program"] == "晶華會"
    assert affiliations["silks_place_yilan"]["network"] == "Silks Hotel Group"
    assert affiliations["crowne_plaza_tainan"]["loyalty_program"] == "IHG One Rewards"
    assert affiliations["crowne_plaza_tainan"]["network"] == "IHG Hotels & Resorts"
    assert affiliations["silks_place_tainan"]["loyalty_program"] == "點十成晶回饋計畫"
    assert affiliations["silks_place_tainan"]["network"] == "Silks Hotel Group"
    assert affiliations["the_lalu_sun_moon_lake"]["loyalty_program"] == "涵碧樓會員專屬"
    assert affiliations["the_lalu_sun_moon_lake"]["brand"] == "The Lalu"
    assert affiliations["hotel_royal_chihpen"]["brand"] == "Hotel Royal"
    assert affiliations["hotel_royal_chihpen"]["network"] == "Hotel Royal Group"
    assert affiliations["mu_jiaoxi_reserve"]["loyalty_program"] == "MU CLUB 寒沐會館"
    assert affiliations["mu_jiaoxi_reserve"]["network"] == "My Humble House Hospitality Group"
    assert affiliations["wyndham_sun_moon_lake"]["loyalty_program"] == "Wyndham Rewards"
    assert affiliations["wyndham_sun_moon_lake"]["network"] == "Wyndham Hotels & Resorts"
    assert affiliations["four_points_penghu"]["loyalty_program"] == "Marriott Bonvoy"
    assert affiliations["four_points_penghu"]["network"] == "Marriott International"
    assert affiliations["grand_cosmos_ruisui"]["loyalty_program"] == "COSMOS CLUB／天合尊寵卡"
    assert affiliations["grand_cosmos_ruisui"]["network"] == "Cosmos Hotels & Resorts"
    assert "Tapestry Collection" in affiliations["hotel_resonance_taipei"]["brand"]
    assert affiliations["doubletree_taipei_zhongshan"]["loyalty_program"] == "Hilton Honors"
    assert affiliations["mitsui_garden_taipei_zhongxiao"]["loyalty_program"] == "MGH Rewards Club"
    assert affiliations["the_landis_taipei"]["loyalty_program"] == "Landis Club"
    assert affiliations["taipei_garden_hotel"]["loyalty_program"] == "COSMOS CLUB"
    assert affiliations["silks_club_kaohsiung"]["brand"] == "The Luxury Collection"
    assert affiliations["silks_club_kaohsiung"]["loyalty_program"] == "Marriott Bonvoy"
    assert affiliations["tai_urban_resort"]["loyalty_program"] == "承億酒店會員俱樂部"
    assert all(row["source_url"].startswith("https://") for row in affiliations.values())

    assert "./data/hotel_affiliations.json" in html
    assert 'id="affiliation"' in html
    assert "brandLoyalty:'品牌定位／會員體系'" in html
    assert "affiliationCell" in html
    assert "loyalty-badge" in html
    assert "program==='__pending__'" in html
    assert "affiliation.source_url" in html


def test_hotel_profiles_publish_evidenced_michelin_restaurant_statistics():
    payload = json.loads(Path("public/data/hotel_profiles.json").read_text(encoding="utf-8"))
    by_id = {item["hotel_id"]: item for item in payload["profiles"]}
    entries = [
        (hotel_id, restaurant)
        for hotel_id, profile in by_id.items()
        for restaurant in profile.get("michelin_restaurants", [])
    ]

    assert len(entries) == 14
    assert {hotel_id for hotel_id, _ in entries} == {
        "capella_taipei",
        "grand_mayfull_taipei",
        "mo_taipei",
        "regent_taipei",
        "palais_de_chine",
        "sheraton_grand_taipei",
        "the_landis_taipei",
    }
    assert all(item["guide_year"] == 2026 for _, item in entries)
    assert all(item["source_url"].startswith("https://guide.michelin.com/") for _, item in entries)
    assert next(
        item for item in by_id["palais_de_chine"]["michelin_restaurants"]
        if item["name"] == "Le Palais"
    )["distinction"] == "three_stars"
    assert next(
        item for item in by_id["capella_taipei"]["michelin_restaurants"]
        if item["name"] == "Mizue"
    )["distinction"] == "two_stars"
    assert next(
        item for item in by_id["grand_mayfull_taipei"]["michelin_restaurants"]
        if item["name"] == "MIPON"
    )["distinction"] == "one_star"
    assert next(
        item for item in by_id["the_landis_taipei"]["michelin_restaurants"]
        if item["name"] == "Paris 1930 de Hideki Takayama"
    )["distinction"] == "selected"
    assert {
        item["name"]
        for hotel_id in {"mo_taipei", "regent_taipei", "sheraton_grand_taipei"}
        for item in by_id[hotel_id]["michelin_restaurants"]
        if item["distinction"] == "selected"
    } == {
        "Bencotto",
        "Robin's Teppanyaki",
        "Tajimaya Shabu Shabu",
        "Thai & Thai",
        "The Dragon",
    }
    assert {
        item["name"]
        for item in by_id["mo_taipei"]["michelin_restaurants"]
        if item.get("relationship") == "located_in_hotel"
    } == {"Tajimaya Shabu Shabu", "Thai & Thai"}

    html = Path("public/hotels.html").read_text(encoding="utf-8")
    assert "michelin_restaurants" in html
    assert "michelinBlock" in html
    assert "有證據的米其林餐廳" in html


def test_lin_health_club_hours_and_age_requirements_have_official_evidence():
    payload = json.loads(Path("public/data/hotel_profiles.json").read_text(encoding="utf-8"))
    profile = next(row for row in payload["profiles"] if row["hotel_id"] == "the_lin_taichung")
    evidence = profile["facilities_evidence"]
    assert set(evidence) == {"pool", "fitness", "sauna", "steam_room"}
    assert all(item["source_type"] == "official" and item["source_url"] in profile["source_urls"]
               for item in evidence.values())
    assert all("17:00" in details and "18:00" in details for details in profile["facility_notes"].values())
    assert "aged 16 and older and 12 and older, respectively" in profile["facility_notes"]["en"]
    assert profile["facilities"]["spa"] is None



def test_hotel_dining_shows_temporary_closures_and_counts_available_venues():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required for the dining status regression")
    html = Path("public/hotels.html").read_text(encoding="utf-8")
    start = html.index("function diningVenueCount(profile)")
    helpers = html[start:html.index("function hotelFacts(h)", start)]
    assert "restaurants:diningVenueCount(p)" in html
    assert "${restaurants??missingValue()}" in html
    assert "${diningStatus(r)}</li>" in html
    checks = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const locale = {zh:'zh-TW', en:'en-US', ja:'ja-JP'};
const esc = value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;');
let lang = 'en';
const data = JSON.parse(fs.readFileSync('public/data/hotel_profiles.json', 'utf8'));
const hotel = data.profiles.find(profile => profile.hotel_id === 'w_taipei');
const yen = hotel.restaurants.find(restaurant => restaurant.name === 'YEN Chinese Restaurant');
assert.equal(diningVenueCount(hotel), 3);
assert.equal(diningVenueCount(null), null);
assert.equal(diningVenueCount({restaurant_count: 0, restaurants: [{}]}), 0);
assert.equal(diningVenueCount({restaurants: [{}]}), 1);
assert.equal(diningStatus({}), '');
assert.match(diningStatus(yen), /Temporarily closed.*Expected reopening June 2027/);
assert.match(diningStatus(yen), /https:\/\/www\.marriott\.com\/.*\/dining\//);
assert.doesNotMatch(diningStatus({...yen, expected_reopening:'2027-13', status_source_url:'javascript:alert(1)'}), /reopening|<a/);
lang = 'zh';
assert.match(diningStatus(yen), /暫停營業.*預計重新開幕 2027年6月/);
lang = 'ja';
assert.match(diningStatus(yen), /一時休業.*再開予定 2027年6月/);
"""
    subprocess.run([node], input=helpers + checks, encoding="utf-8", check=True)


def test_hotel_room_table_uses_published_room_ids():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required for the hotel room table regression")
    html = Path("public/hotels.html").read_text(encoding="utf-8")
    room_rows = re.search(r"^function roomRows\(id\)\{.*?^\}", html, re.M | re.S).group()
    script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const load = path => JSON.parse(fs.readFileSync('public/data/' + path,'utf8'));
const id = 'intercontinental_taipei';
const profiles = new Map(load('hotel_profiles.json').profiles.map(room => [room.hotel_id,room]));
const roomTypesByHotel = new Map([[id,new Map(load('room_type_dimension.json').room_types
  .filter(room => room.hotel_id === id).map(room => [room.stable_room_type_id,room]))]]);
const lang = 'ja';
const locale = {ja:'ja-JP'};
const roomLabel = room => room.name_ja;
const rateRoomLabel = rate => rate.room_type_name;
const suiteId = 'rt_13a24fe5b993938c';
const rates = [
  {hotel_id:id,stable_room_type_id:suiteId,room_type_code:'source-a',
    room_type_name:'Broken�label',room_size_sqm:48,nightly_adr_twd:21090},
  {hotel_id:id,stable_room_type_id:suiteId,room_type_code:'source-b',
    room_type_name:'Junior Suite',room_size_sqm:43,nightly_adr_twd:20000}
];
rates.push({hotel_id:id,room_type_code:'unmatched',room_type_name:'Different suite',
  room_size_sqm:48,nightly_adr_twd:99999});
rates.push({hotel_id:id,room_type_code:'invalid',room_type_name:'Broken�label',
  room_size_sqm:48,nightly_adr_twd:88888});
const rows = roomRows(id);
assert.ok(rows.every(row => !row.values.includes(88888)));
const suites = rows.filter(row => row.name === 'ジュニア スイートルーム');
assert.equal(suites.length, 1);
assert.equal(suites[0].sizeMin, 43);
assert.equal(suites[0].sizeMax, 48);
assert.deepEqual(suites[0].values, [21090,20000]);
assert.deepEqual(rows.find(row => row.name === 'Different suite').values,[99999]);
assert.deepEqual(rows.find(row => row.name === 'ジュニアスイート キング').values, []);
roomTypesByHotel.clear();
assert.deepEqual(roomRows(id).find(row => row.name === 'ジュニア スイートルーム').values,[21090,20000]);
"""
    result = subprocess.run(
        [node], input=room_rows + "\n" + script, encoding="utf-8",
        capture_output=True, timeout=15,
    )
    assert result.returncode == 0, result.stderr


def test_hotel_profile_fragment_selects_catalog_entry_without_reload():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required for the hotel profile fragment regression")
    html = Path("public/hotels.html").read_text(encoding="utf-8")
    implementation = html.split("function hotelIdFromHash(){", 1)[1].split(
        "function activateComparisonRows()", 1
    )[0]
    script = r"""
const assert = require('node:assert/strict');
const catalog = ['capella_taipei','hyatt_centric_east_taipei','caption_by_hyatt_tainan_city_center']
  .map(id=>({id}));
const location = {hash:'#capella_taipei'};
let selectedId='capella_taipei';
let displayed = selectedId;
let onHashChange;
const loading=[];
const active=new Map();
const rows=catalog.map(({id})=>({dataset:{hotel:id},
  closest:()=>({setAttribute:(_name,value)=>active.set(id,value)})}));
const window={addEventListener:(name,callback)=>{assert.equal(name,'hashchange');onHashChange=callback}};
const document={querySelectorAll:()=>rows,querySelector:()=>({scrollIntoView(){}})};
const history={replaceState:(_state,_title,hash)=>{location.hash=hash}};
const renderDetail=()=>{displayed=selectedId};
const loadHotelRateDetails=id=>{loading.push(id);return Promise.resolve()};
"""
    checks = r"""
location.hash='#hyatt_centric_east_taipei';
onHashChange();
assert.equal(displayed,'hyatt_centric_east_taipei');
assert.equal(active.get(displayed),'true');
assert.equal(active.get('capella_taipei'),'false');
location.hash='#caption%5Fby%5Fhyatt%5Ftainan%5Fcity%5Fcenter';
onHashChange();
assert.equal(displayed,'caption_by_hyatt_tainan_city_center');
location.hash='#%E0%A4%A';
onHashChange();
assert.equal(displayed,'caption_by_hyatt_tainan_city_center');
location.hash='#no-such-hotel';
onHashChange();
assert.equal(loading.length,2);
openHotelProfile('capella_taipei');
assert.equal(displayed,'capella_taipei');
assert.equal(location.hash,'#capella_taipei');
"""
    result = subprocess.run(
        [node], input=script + "function hotelIdFromHash(){" + implementation + checks,
        encoding="utf-8", capture_output=True, timeout=15,
    )
    assert result.returncode == 0, result.stderr


def test_hotel_map_popup_distinguishes_approximate_projects_from_bookable_hotels():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required for the map popup regression")

    html = Path("public/map.html").read_text(encoding="utf-8")
    implementation = html[html.index("const approximateProjectPoint"):html.index("renderKey=function")]
    script = r"""
const assert = require('node:assert/strict');
const lang = 'en';
const view = 'taiwan';
const historyByHotel = new Map();
const CITY_LABELS = {};
const label = (_labels, value) => value;
const hotelName = row => row.hotel_id;
const esc = value => String(value).replaceAll('&', '&amp;');
const openingLabel = () => 'Opening pending';
const T = {en: {
  upcoming:'Upcoming', projectLocationNote:'Announced project location',
  approximateProjectLocation:'Approximate location', booking:'Official booking',
  projectSource:'Project details', locationSource:'Location source',
  profile:'Hotel profile', noPrice:'No price', historyMedian:'Historical median'
}};
let popup;
"""
    checks = r"""
const project = {
  hotel_id:'portrait_taipei', city:'Taipei', opening_status:'upcoming',
  accuracy:'nearby_landmark_approximation', source_url:'https://example.com/project',
  coordinate_source_url:'https://example.com/location',
  booking_url:'https://example.com/booking'
};
const approximate = popup(project);
assert.match(approximate, /Approximate location/);
assert.match(approximate, /Project details/);
assert.match(approximate, /Location source/);
assert.ok(approximate.includes('href="https://example.com/location"'));
assert.match(approximate, /https:\/\/example\.com\/project/);
assert.doesNotMatch(approximate, /Official booking|example\.com\/booking|Historical median/);
const exact = popup({...project, accuracy:'project_site', coordinate_source_url:project.source_url});
assert.match(exact, /Announced project location/);
assert.doesNotMatch(exact, /Approximate location|Location source/);
const operating = popup({...project, opening_status:'operating'});
assert.match(operating, /Official booking/);
assert.match(operating, /Historical median/);
assert.doesNotMatch(operating, /Approximate location|Project details|Location source/);
"""
    result = subprocess.run(
        [node], input=script + implementation + checks,
        encoding="utf-8", capture_output=True, timeout=15,
    )
    assert result.returncode == 0, result.stderr


def test_hotel_profile_official_freshness_uses_adapter_history_and_cadence():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required to execute the dashboard JavaScript")
    html = Path("public/hotels.html").read_text(encoding="utf-8")
    helper = html.split("function officialCollectionState(", 1)[1].split(
        "function renderOfficialCollection(", 1
    )[0]
    assert "collectionHealth=new Map((healthData.adapters||[])" in html
    assert "${renderOfficialCollection(h)}" in html
    assert "timeZone:'Asia/Taipei'" in html
    checks = '''
const assert = require('node:assert/strict');
const now = Date.parse('2026-12-10T10:00:00Z');
const active = {enabled:true};
const success = {last_success_at:'2026-12-09T01:00:00Z',last_status:'empty'};
assert.deepEqual(officialCollectionState(active, success, now), {
    lastSuccess: Date.parse(success.last_success_at),
    cooldown: null, freshness: 'fresh', lastStatus: 'empty',
});
const late = {...success,last_success_at:'2026-12-08T10:00:00Z',
    cooldown_until:'2026-12-11T00:00:00Z',last_status:'failed'};
const state = officialCollectionState(active, late, now);
assert.equal(state.freshness, 'stale');
assert.equal(state.cooldown, Date.parse(late.cooldown_until));
assert.equal(officialCollectionState({...active,collection_frequency:'weekly'}, late, now).freshness, 'fresh');
assert.equal(officialCollectionState(active, null, now).freshness, 'unavailable');
assert.equal(officialCollectionState(active, {last_success_at:'2026-12-11T00:00:00Z'}, now).lastSuccess, null);
assert.equal(officialCollectionState({enabled:false}, null, now).freshness, 'unscheduled');
'''
    subprocess.run(
        [node], input="function officialCollectionState(" + helper + checks,
        encoding="utf-8", check=True,
    )


def test_hotel_profile_grid_keeps_wide_tables_inside_scroll_containers():
    from pathlib import Path

    html = Path("public/hotels.html").read_text(encoding="utf-8")
    assert ".detail-grid>*{min-width:0;overflow-wrap:anywhere}" in html
    assert ".room-table table{min-width:720px}" in html
    assert ".table-wrap{overflow" in html


def test_filtered_export_time_matches_visible_rows_and_json():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is required to execute the dashboard JavaScript")
    html = Path("public/index.html").read_text(encoding="utf-8")
    helpers = html[html.index("function latestFilteredQuery("):html.index("function latestExportButtons(")]
    checks = """
const assert = require('node:assert/strict');
const status = {classList:{toggle(){}}, dataset:{}};
const document = {querySelector:()=>status};
const lang='en', locale={en:'en-US'}, T={en:{exportScopeReady:'{batch}|{count}'}};
const latestDetailsIndex={latest_queried_at:'2030-01-01T00:00:00Z'};
const rows=[{queried_at:'2026-10-17T01:00:00+08:00'}, {queried_at:'2026-10-16T20:30:00Z'}, {queried_at:'bad'}];
for(const [items,expected] of [[rows,rows[1].queried_at],[rows.slice(0,1),rows[0].queried_at],[[],null],[[{}],null]]){
  assert.equal(latestExportScope(items).latest_queried_at,expected);
  updateLatestExportScope(items,'ready');
  const stamp=expected?new Date(expected).toLocaleString('en-US',{timeZone:'Asia/Taipei'}):'—';
  assert.equal(status.textContent,stamp+'|'+items.length);
}
"""
    subprocess.run([node], input=helpers + checks, text=True, encoding="utf-8", check=True)


def test_hotel_profile_missing_fields_use_a_legend_and_combined_fees_stay_separate():
    html = Path("public/hotels.html").read_text("utf8")
    assert 'id="missingLegend"' in html
    assert '<details class="missing-details">' in html
    assert 'value==null){missing.push(label);continue}' in html
    assert 'value?t.yes:t.no' in html
    data = json.loads(Path("public/data/hotel_profiles.json").read_text("utf8"))
    hotel = next(h for h in data["profiles"] if h["hotel_id"] == "okura_prestige_taipei")
    assert hotel.get("service_charge_percent") is None
    charge = hotel["combined_room_charge"]
    assert charge["percent"] == 15 and charge["source_type"] == "official"
    assert charge["source_url"].endswith("/room-detail/okura-prestige-room/")


def test_marriott_official_room_links_and_published_terms():
    data = Path("public/data")
    hotel = next(h for h in json.loads((data / "hotel_profiles.json").read_bytes())["profiles"]
                 if h["hotel_id"] == "taipei_marriott")
    rooms = json.loads((data / "room_type_dimension.json").read_bytes())["room_types"]
    expected = {"Classic Room": (10, 40), "Deluxe Room": (11, 40), "Premier Room": (81, 40),
                "Homey Room": (13, 51), "Privilege Room": (14, 40), "Comfort Suite": (16, 65),
                "Brilliant Suite": (18, 80)}
    actual = {r["name_en"]: r for r in rooms if r["hotel_id"] == "taipei_marriott"}
    assert actual.keys() == expected.keys()
    for name, (page, area) in expected.items():
        url = f"https://www.taipeimarriott.com.tw/websev?cat=page&id={page}"
        assert url in hotel["source_urls"]
        assert actual[name]["size_sqm"] == area
        assert actual[name]["evidence"]["source_url"] == url
        assert actual[name]["evidence"]["source_type"] == "official"
    for lang in ("zh", "en", "ja"):
        assert "5.5%" in hotel[f"service_charge_note_{lang}"]
    assert "萬豪套房" in hotel["lounge"]["access_zh"]
    html = Path("public/hotels.html").read_text(encoding="utf8")
    assert "${roomSourceLabel(r)}" in html
    assert "evidence?.source_type!=='official'" in html
