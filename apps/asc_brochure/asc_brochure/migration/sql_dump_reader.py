"""Minimal mysqldump reader.

Streams a mysqldump .sql file and yields decoded row values for chosen
tables, without needing a live MySQL/MariaDB server to restore into. Written
for this migration because the local bench's MariaDB root credentials aren't
available to this script, only the Frappe site's own scoped DB user is - so
restoring a separate `asc_legacy` database isn't possible here. Streaming the
dump directly is also the more portable option: it works against the raw
.sql backup on any machine, with no separate "restore a scratch database"
step required.

Only handles the single-row-per-line INSERT format the ASC dumps use
(one tuple per line, statement terminated by a line ending in ");").
"""

import re

_INSERT_RE = re.compile(r"^INSERT INTO `(\w+)`.*?VALUES\s*(.*)$", re.DOTALL)


def read_tables(file_path, table_names):
	"""Yields (table_name, [values...]) for every row of the given tables."""
	wanted = set(table_names)
	current_table = None
	buffer = []

	with open(file_path, encoding="utf-8", errors="replace") as f:
		for line in f:
			if current_table is None:
				match = _INSERT_RE.match(line)
				if match and match.group(1) in wanted:
					current_table = match.group(1)
					buffer = [match.group(2)]
					if line.rstrip().endswith(");"):
						yield from _flush(current_table, buffer)
						current_table = None
				continue

			buffer.append(line)
			if line.rstrip().endswith(");"):
				yield from _flush(current_table, buffer)
				current_table = None


def _flush(table, buffer):
	blob = "".join(buffer)
	for raw_fields in _split_value_tuples(blob):
		yield table, [_unescape(v) for v in raw_fields]


def _split_value_tuples(blob):
	rows = []
	i, n = 0, len(blob)
	while i < n:
		if blob[i] == "(":
			fields, i = _parse_tuple(blob, i + 1)
			rows.append(fields)
		else:
			i += 1
	return rows


def _parse_tuple(s, i):
	fields = []
	chars = []
	in_string = False
	quote = ""
	n = len(s)

	while i < n:
		c = s[i]
		if in_string:
			if c == "\\" and i + 1 < n:
				chars.append(c)
				chars.append(s[i + 1])
				i += 2
				continue
			if c == quote:
				in_string = False
			chars.append(c)
			i += 1
			continue

		if c in ("'", '"'):
			in_string = True
			quote = c
			chars.append(c)
			i += 1
			continue
		if c == ",":
			fields.append("".join(chars).strip())
			chars = []
			i += 1
			continue
		if c == ")":
			fields.append("".join(chars).strip())
			return fields, i + 1
		chars.append(c)
		i += 1

	fields.append("".join(chars).strip())
	return fields, i


_ESCAPES = {
	"\\\\": "\\",
	"\\'": "'",
	'\\"': '"',
	"\\n": "\n",
	"\\r": "\r",
	"\\t": "\t",
	"\\0": "\0",
}
_ESCAPE_RE = re.compile("|".join(re.escape(k) for k in _ESCAPES))


def _unescape(raw):
	raw = raw.strip()
	if raw == "NULL":
		return None
	if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in ("'", '"'):
		inner = raw[1:-1]
		return _ESCAPE_RE.sub(lambda m: _ESCAPES[m.group(0)], inner)
	return raw
