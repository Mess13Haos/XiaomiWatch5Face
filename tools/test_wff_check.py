"""Negative tests: the checker must catch the classic WFF mistakes.

Each mutation produces *well-formed* XML, so a pass means the checker
really understood the rule rather than tripping over a parse error.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from wff_check import check

SRC = Path(__file__).resolve().parent.parent / "watchface" / "src" / "main" / "res" / "raw" / "watchface.xml"
base = SRC.read_text(encoding="utf-8")
TMP = Path(__file__).parent / "_broken.xml"

HEAD = '<?xml version="1.0" encoding="UTF-8"?>\n<WatchFace width="480" height="480">\n  <Scene>\n'
TAIL = "  </Scene>\n</WatchFace>\n"

cases = [
    # rotation belongs on PartDraw, shapes have no angle attribute
    ("angle on a shape",
     lambda t: t.replace(
         'angle="45" pivotX="0.5" pivotY="0.5">\n'
         '                <Rectangle x="0" y="0" width="18" height="18">',
         '>\n'
         '                <Rectangle x="0" y="0" width="18" height="18" angle="45">')),
    # Compare must not be empty
    ("empty Compare",
     lambda t: HEAD +
     '    <Condition>\n'
     '      <Expressions><Expression name="a">[STEP_COUNT]</Expression></Expressions>\n'
     '      <Compare expression="a"/>\n'
     '    </Condition>\n' + TAIL),
    # PartText must contain exactly one Text
    ("Condition inside PartText",
     lambda t: t.replace(
         '<PartText x="0" y="28" width="130" height="44">\n'
         '                <Text align="CENTER" maxLines="1">\n'
         '                    <Font family="SYNC_TO_DEVICE" size="32" color="#ffffffff">\n'
         '                        <Template><![CDATA[%s]]>\n'
         '                            <Parameter expression="[STEP_COUNT]" />',
         '<PartText x="0" y="28" width="130" height="44">\n'
         '                <Condition><Expressions><Expression name="q">[STEP_COUNT]'
         '</Expression></Expressions><Compare expression="q"><Text/></Compare></Condition>\n'
         '                <Text align="CENTER" maxLines="1">\n'
         '                    <Font family="SYNC_TO_DEVICE" size="32" color="#ffffffff">\n'
         '                        <Template><![CDATA[%s]]>\n'
         '                            <Parameter expression="[STEP_COUNT]" />')),
    # data sources are a closed list
    ("unknown data source",
     lambda t: t.replace("[STEP_COUNT]", "[STEP_TOTAL]")),
    # TimeText format is a fixed grammar (hh:mm:ss, not HH:mm:ss)
    ("bad TimeText format",
     lambda t: t.replace('format="hh:mm:ss"', 'format="HH:mm:ss"')),
    # Group requires a name
    ("Group without name",
     lambda t: t.replace('<Group name="steps"', '<Group')),
    # "--" is illegal inside an XML comment: caught by the parser itself,
    # which is the correct outcome for this case
    ("broken XML comment",
     lambda t: t.replace("<!-- ========== Steps ========== -->",
                         "<!-- ---- Steps ---- -->"),
     True),
    # Stroke needs a thickness
    ("Stroke without thickness",
     lambda t: t.replace('<Stroke color="#ff2a2f33" thickness="2" />',
                         '<Stroke color="#ff2a2f33" />')),
    # a flat chain of Compare elements loses every branch but the first
    ("several Compare elements",
     lambda t: HEAD +
     '    <Condition>\n'
     '      <Expressions>\n'
     '        <Expression name="a">[BATTERY_PERCENT] &gt;= 30</Expression>\n'
     '        <Expression name="b">[BATTERY_PERCENT] &gt;= 10</Expression>\n'
     '      </Expressions>\n'
     '      <Compare expression="a"><Text/></Compare>\n'
     '      <Compare expression="b"><Text/></Compare>\n'
     '      <Default><Text/></Default>\n'
     '    </Condition>\n' + TAIL),
    # Compare must reference a declared Expression name
    ("Compare referencing unknown expression",
     lambda t: t.replace('<Compare expression="level_good">',
                         '<Compare expression="nope">')),
]

failed = 0
for case in cases:
    label, mutate = case[0], case[1]
    expect_parse_error = case[2] if len(case) > 2 else False
    broken = mutate(base)
    if broken == base:
        print(f"SKIP (pattern not found): {label}")
        failed += 1
        continue
    TMP.write_text(broken, encoding="utf-8")
    issues = check(str(TMP))
    parse_only = len(issues) == 1 and "not well-formed" in issues[0]
    ok = bool(issues) and (parse_only == expect_parse_error)
    if ok:
        print(f"CAUGHT  {label}: {issues[0][:88]}")
    else:
        print(f"MISSED  {label}  -> {issues[:1]}")
        failed += 1

TMP.unlink(missing_ok=True)
print("\nNegative tests:", "ALL CAUGHT" if failed == 0 else f"{failed} MISSED")
sys.exit(1 if failed else 0)
