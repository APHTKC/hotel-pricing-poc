// A single-sheet Office Open XML workbook with uncompressed ZIP entries.
export const XLSX_MIME = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';

const encoder = new TextEncoder();
const spreadsheet = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main';
const relationship = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';
const packageRelationships = 'http://schemas.openxmlformats.org/package/2006/relationships';
const xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
const numericRateFields = new Set([
  'room_size_sqm', 'rooms', 'adults', 'children', 'nights', 'lead_days',
  'price_before_tax', 'service_charge', 'tax', 'total_price', 'total_twd',
  'nightly_adr_twd', 'price_per_sqm', 'display_total', 'display_nightly_adr',
  'display_price_per_sqm',
]);

const crcTable = Uint32Array.from({length: 256}, (_, value) => {
  for (let bit = 0; bit < 8; bit++) {
    value = (value >>> 1) ^ ((value & 1) ? 0xedb88320 : 0);
  }
  return value;
});

function crc32(bytes) {
  let crc = 0xffffffff;
  for (const byte of bytes) crc = (crc >>> 8) ^ crcTable[(crc ^ byte) & 255];
  return (crc ^ 0xffffffff) >>> 0;
}

function zipFiles(files) {
  const parts = [];
  const central = [];
  let offset = 0;
  let centralSize = 0;
  for (const [path, content] of Object.entries(files)) {
    const name = encoder.encode(path);
    const bytes = encoder.encode(content);
    const checksum = crc32(bytes);
    const local = new DataView(new ArrayBuffer(30 + name.length));
    local.setUint32(0, 0x04034b50, true);
    local.setUint16(4, 20, true);
    local.setUint16(12, 33, true); // DOS date 1980-01-01.
    local.setUint32(14, checksum, true);
    local.setUint32(18, bytes.length, true);
    local.setUint32(22, bytes.length, true);
    local.setUint16(26, name.length, true);
    new Uint8Array(local.buffer, 30).set(name);
    parts.push(local.buffer, bytes);

    const entry = new DataView(new ArrayBuffer(46 + name.length));
    entry.setUint32(0, 0x02014b50, true);
    entry.setUint16(4, 20, true);
    entry.setUint16(6, 20, true);
    entry.setUint16(14, 33, true);
    entry.setUint32(16, checksum, true);
    entry.setUint32(20, bytes.length, true);
    entry.setUint32(24, bytes.length, true);
    entry.setUint16(28, name.length, true);
    entry.setUint32(42, offset, true);
    new Uint8Array(entry.buffer, 46).set(name);
    central.push(entry.buffer);
    centralSize += entry.byteLength;
    offset += local.byteLength + bytes.length;
  }

  const end = new DataView(new ArrayBuffer(22));
  end.setUint32(0, 0x06054b50, true);
  end.setUint16(8, central.length, true);
  end.setUint16(10, central.length, true);
  end.setUint32(12, centralSize, true);
  end.setUint32(16, offset, true);
  return new Blob([...parts, ...central, end.buffer], {type: XLSX_MIME});
}

function columnName(index) {
  let name = '';
  for (let position = index + 1; position > 0; position = Math.floor((position - 1) / 26)) {
    name = String.fromCharCode(65 + (position - 1) % 26) + name;
  }
  return name;
}

function cell(ref, value, numeric = false) {
  if (value == null) return '';
  if (typeof value === 'boolean') return `<c r="${ref}" t="b"><v>${Number(value)}</v></c>`;
  if (typeof value === 'number' || (numeric && typeof value === 'string' && /^-?\d+(?:\.\d+)?$/.test(value))) {
    const number = Number(value);
    return Number.isFinite(number) ? `<c r="${ref}"><v>${number}</v></c>` : '';
  }
  const text = String(value)
    .replace(/_x[0-9a-f]{4}_/gi, token => '_x005F_' + token.slice(1))
    .replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]/g, c => `_x${c.charCodeAt(0).toString(16).padStart(4, '0')}_`)
    .replace(/[&<>\r]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '\r': '&#13;'}[c]));
  // Inline strings keep text and identifier values out of formula parsing.
  return `<c r="${ref}" t="inlineStr"><is><t xml:space="preserve">${text}</t></is></c>`;
}

export function rateWorkbook(columns, rows) {
  if (!columns.length || columns.length > 16384 || rows.length >= 1048576) {
    throw new RangeError('Export exceeds Excel worksheet dimensions');
  }
  const letters = columns.map((_, index) => columnName(index));
  const sheetRows = [`<row r="1">${columns.map((key, index) => cell(letters[index] + '1', key)).join('')}</row>`];
  for (const [index, row] of rows.entries()) {
    const number = index + 2;
    const cells = columns.map((key, position) => cell(letters[position] + number, row[key], numericRateFields.has(key)));
    sheetRows.push(`<row r="${number}">${cells.join('')}</row>`);
  }
  const range = `A1:${letters.at(-1)}${rows.length + 1}`;
  return zipFiles({
    '[Content_Types].xml': xml + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
    '_rels/.rels': xml + `<Relationships xmlns="${packageRelationships}"><Relationship Id="rId1" Type="${relationship}/officeDocument" Target="xl/workbook.xml"/></Relationships>`,
    'xl/workbook.xml': xml + `<workbook xmlns="${spreadsheet}" xmlns:r="${relationship}"><bookViews><workbookView/></bookViews><sheets><sheet name="Rates" sheetId="1" r:id="rId1"/></sheets></workbook>`,
    'xl/_rels/workbook.xml.rels': xml + `<Relationships xmlns="${packageRelationships}"><Relationship Id="rId1" Type="${relationship}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>`,
    'xl/worksheets/sheet1.xml': xml + `<worksheet xmlns="${spreadsheet}"><dimension ref="${range}"/><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><sheetData>${sheetRows.join('')}</sheetData><autoFilter ref="${range}"/></worksheet>`,
  });
}
