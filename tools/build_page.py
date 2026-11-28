"""Generate kemiao_journal/web_page.h from tools/kemiao_stamp.html."""
html = open("tools/kemiao_stamp.html", encoding="utf-8").read()
if ")KMHTML\"" in html:
    raise SystemExit("raw string delimiter clash")
out = (
    "#pragma once\n"
    "#include <Arduino.h>\n\n"
    'static const char KEMIAO_PAGE[] PROGMEM = R"KMHTML(' + html + ')KMHTML";\n'
)
open("kemiao_journal/web_page.h", "w", encoding="utf-8", newline="\n").write(out)
print("web_page.h", len(out.encode("utf-8")), "bytes")