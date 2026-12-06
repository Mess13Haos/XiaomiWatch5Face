"""Structural check for a Watch Face Format (v2) watchface.xml.

The official Google WFF XSD cannot be loaded by strict validators (it puts
maxOccurs="unbounded" inside xs:all), so this checker encodes the rules that
were read directly out of the schema files:

  documents/2/watchface.xsd              - root children, width/height
  documents/2/sceneElement.xsd           - Scene children
  documents/2/group/groupElement.xsd     - Group: name + x/y/width/height
  documents/2/group/part/abstractPartType.xsd - common part attributes
  documents/2/group/part/text/partTextElement.xsd - exactly one Text element
  documents/2/group/part/draw/shape/*.xsd - shapes: no angle / no pivot
  documents/2/clock/timeText.xsd         - format pattern
  documents/2/common/conditionElement.xsd - Condition: Expressions + >=1 Compare
                                             (only the first Compare is ever
                                             evaluated by the renderer, so
                                             multi-way branches must nest)

Usage: python wff_check.py <watchface.xml>
"""
import re
import sys
import xml.etree.ElementTree as ET

# Scene allows these direct children (sceneElement.xsd)
SCENE_CHILDREN = {
    "Group", "PartText", "PartImage", "PartAnimatedImage", "PartDraw",
    "Condition", "ListConfiguration", "BooleanConfiguration", "Variant",
    "ComplicationSlot", "AnalogClock", "DigitalClock",
}

# Group allows these children (groupElement.xsd)
GROUP_CHILDREN = SCENE_CHILDREN | {"Localization", "Gyro", "Launch", "Transform",
                                  "ScreenReader"}

# Condition/Compare/Default bodies (conditionElement.xsd _CompareChild)
COMPARE_CHILDREN = GROUP_CHILDREN | {"Condition"}

# AbstractPartType: attributes shared by every Part* element
PART_ATTRS = {
    "x", "y", "width", "height", "pivotX", "pivotY", "angle", "alpha", "name",
    "scaleX", "scaleY", "renderMode", "tintColor", "marginLeft", "marginTop",
    "marginRight", "marginBottom",
}
PART_CHILDREN = {"Localization", "Transform", "Variant", "Gyro", "Launch",
                 "ScreenReader"}

# Shapes: only x/y/width/height (+ corner radii), no angle, no pivot (shape/*.xsd)
SHAPE_ATTRS = {
    "Ellipse": {"x", "y", "width", "height"},
    "Rectangle": {"x", "y", "width", "height"},
    "RoundRectangle": {"x", "y", "width", "height", "cornerRadiusX",
                       "cornerRadiusY"},
    # Line uses start/end points instead of a bounding box (lineElement.xsd)
    "Line": {"startX", "startY", "endX", "endY"},
}
SHAPE_CHILDREN = {"Stroke", "Fill", "Transform"}

TIME_FORMAT = re.compile(
    r"h{2}_(1\d|1)|m{2}_(1\d|1)|s{2}_(1\d|1)"
    r"|((h{1,2}):m{1,2}:s{1,2}|(h{1,2}):m{1,2})|(h{1,2})|m{1,2}|s{1,2}"
)

COLOR = re.compile(r"^#([0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")

# Data sources used in expressions, from documents/2/common/attributes/sourceType.xsd
SOURCES = {
    "DAY_Z", "MONTH_Z", "YEAR", "DAY_OF_WEEK_F", "DAY_OF_WEEK_S", "IS_24_HOUR_MODE",
    "AMPM_STRING", "STEP_COUNT", "HEART_RATE", "BATTERY_PERCENT", "BATTERY_IS_LOW",
    "BATTERY_CHARGING_STATUS",
    "WEATHER.IS_AVAILABLE", "WEATHER.CONDITION_NAME", "WEATHER.TEMPERATURE",
    "WEATHER.TEMPERATURE_UNIT", "HOUR_0_23", "SECONDS_IN_DAY",
    "SECOND", "MINUTE", "SECOND_MILLISECOND",
}
FUNCTIONS = {"round", "floor", "ceil", "clamp", "icuText", "numberFormat",
             "abs", "sqrt", "pow", "subText", "textLength"}


def check(path):
    problems = []
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as e:
        return [f"XML is not well-formed: {e}"]

    if root.tag != "WatchFace":
        return [f"root element must be WatchFace, got {root.tag}"]

    for req in ("width", "height"):
        if req not in root.attrib:
            problems.append(f"WatchFace: missing required attribute '{req}'")

    scene = root.find("Scene")
    if scene is None:
        return problems + ["WatchFace: Scene element is required"]

    for child in scene:
        if child.tag not in SCENE_CHILDREN:
            problems.append(f"Scene: <{child.tag}> is not allowed")

    # ---- walk every Group / Part / Condition ----------------------------
    def check_body(node, allowed, where):
        for c in node:
            if c.tag not in allowed:
                problems.append(f"{where}: <{c.tag}> is not allowed here")

    def check_part(el):
        tag = el.tag
        for req in ("x", "y", "width", "height"):
            if req not in el.attrib:
                problems.append(f"{tag}: missing required attribute '{req}'")
        for a in el.attrib:
            if a not in PART_ATTRS:
                problems.append(f"{tag}: unknown attribute '{a}'")
        for c in el:
            if c.tag not in PART_CHILDREN and c.tag not in {
                    "Text", "TextCircular", "Image", "Images", "ImageFilters",
                    "DrawElement"} and c.tag not in SHAPE_ATTRS and c.tag != "Condition":
                problems.append(f"{tag}: <{c.tag}> is not allowed inside")
        # shapes inside PartDraw
        if tag == "PartDraw":
            shapes = [c for c in el if c.tag in SHAPE_ATTRS]
            if not shapes:
                problems.append("PartDraw: needs at least one shape")
            for sh in shapes:
                for req in SHAPE_ATTRS[sh.tag]:
                    if req not in sh.attrib:
                        problems.append(f"{sh.tag}: missing '{req}'")
                for a in sh.attrib:
                    if a not in SHAPE_ATTRS[sh.tag]:
                        problems.append(
                            f"{sh.tag}: attribute '{a}' is not allowed "
                            f"(rotation belongs on PartDraw)")
                for sc in sh:
                    if sc.tag not in SHAPE_CHILDREN:
                        problems.append(f"{sh.tag}: <{sc.tag}> is not allowed")
                    if sc.tag in ("Stroke", "Fill"):
                        if "color" not in sc.attrib:
                            problems.append(f"{sh.tag}: 'color' is required")
                        elif not COLOR.match(sc.get("color")):
                            problems.append(
                                f"{sh.tag}: bad color '{sc.get('color')}'")
                        if sc.tag == "Stroke" and "thickness" not in sc.attrib:
                            problems.append("Stroke: 'thickness' is required")
        # PartText: exactly one Text/TextCircular
        if tag == "PartText":
            texts = [c for c in el if c.tag in ("Text", "TextCircular")]
            if len(texts) != 1:
                problems.append(
                    f"PartText: needs exactly one Text element, found {len(texts)}")
            for t in texts:
                for a in t.attrib:
                    if a not in ("align", "ellipsis", "maxLines"):
                        problems.append(f"Text: unknown attribute '{a}'")
                fonts = [f for f in t if f.tag in ("Font", "BitmapFont")]
                if not fonts:
                    problems.append("Text: needs a Font or BitmapFont")
                for f in fonts:
                    if "family" not in f.attrib or "size" not in f.attrib:
                        problems.append(f"{f.tag}: 'family' and 'size' required")
                    for fc in f:
                        if fc.tag not in ("Template", "InlineImage", "Upper",
                                          "Lower", "OutGlow", "Shadow"):
                            problems.append(f"{f.tag}: <{fc.tag}> is not allowed")

    def check_condition(el):
        exprs = el.find("Expressions")
        if exprs is None:
            problems.append("Condition: Expressions is required")
            return
        names = set()
        for e in exprs:
            if e.tag != "Expression":
                problems.append(f"Expressions: <{e.tag}> is not allowed")
                continue
            n = e.get("name")
            if not n:
                problems.append("Expression: 'name' is required")
            if n in names:
                problems.append(f"Expression: duplicate name '{n}'")
            names.add(n)
            check_sources(e.text or "", problems)
        compares = [c for c in el if c.tag == "Compare"]
        if not compares:
            problems.append("Condition: at least one Compare is required")
        # conditionElement.xsd allows Compare maxOccurs="unbounded", but the
        # Wear OS renderer evaluates only the first Compare and then falls
        # back to Default, so a flat if/else-if/else chain silently drops
        # every branch after the first. Nest Condition inside Default instead.
        if len(compares) > 1:
            problems.append(
                f"Condition: {len(compares)} Compare elements - the renderer "
                "uses only the first one, nest Condition inside Default")
        for c in compares:
            ref = c.get("expression")
            if not ref:
                problems.append("Compare: 'expression' is required")
            elif ref not in names:
                problems.append(f"Compare: unknown expression name '{ref}'")
            if len(list(c)) < 1:
                problems.append("Compare: body must not be empty")
            check_body(c, COMPARE_CHILDREN, "Compare")
            for cc in c:
                dispatch(cc)
        dflt = el.find("Default")
        if dflt is not None:
            check_body(dflt, COMPARE_CHILDREN, "Default")
            for cc in dflt:
                dispatch(cc)
        extra = [c.tag for c in el if c.tag not in ("Expressions", "Compare",
                                                   "Default")]
        for t in extra:
            problems.append(f"Condition: <{t}> is not allowed")

    def check_sources(text, out):
        for src in re.findall(r"\[([A-Za-z0-9_.]+)\]", text):
            if src not in SOURCES:
                out.append(f"expression: unknown data source [{src}]")
        for fn in re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\(", text):
            if fn not in FUNCTIONS and fn not in ("if",):
                out.append(f"expression: unknown function {fn}()")

    def check_templates(node):
        """Validate data sources used inside Template/Parameter."""
        for el in node.iter():
            if el.tag == "Parameter":
                check_sources(el.get("expression", ""), problems)

    def dispatch(el):
        if el.tag == "Group":
            for req in ("name", "x", "y", "width", "height"):
                if req not in el.attrib:
                    problems.append(f"Group: missing required attribute '{req}'")
            check_body(el, GROUP_CHILDREN, "Group")
        elif el.tag in ("PartText", "PartDraw", "PartImage"):
            check_part(el)
        elif el.tag == "Condition":
            check_condition(el)
        elif el.tag == "DigitalClock":
            for req in ("x", "y", "width", "height"):
                if req not in el.attrib:
                    problems.append(f"DigitalClock: missing '{req}'")
            tt = [c for c in el if c.tag == "TimeText"]
            if not tt:
                problems.append("DigitalClock: needs at least one TimeText")
            for c in el:
                if c.tag not in ("TimeText", "Localization", "Variant"):
                    problems.append(f"DigitalClock: <{c.tag}> is not allowed")
            for t in tt:
                fmt = t.get("format")
                if not fmt:
                    problems.append("TimeText: 'format' is required")
                elif not TIME_FORMAT.fullmatch(fmt):
                    problems.append(f"TimeText: invalid format '{fmt}'")
                for req in ("x", "y", "width", "height"):
                    if req not in t.attrib:
                        problems.append(f"TimeText: missing '{req}'")
                for c in t:
                    if c.tag not in ("Font", "BitmapFont", "Variant"):
                        problems.append(f"TimeText: <{c.tag}> is not allowed")
                    if c.tag == "Font":
                        for req in ("family", "size"):
                            if req not in c.attrib:
                                problems.append(f"Font: missing '{req}'")
                        w = c.get("weight")
                        if w and w not in {"THIN", "ULTRA_LIGHT", "EXTRA_LIGHT",
                                           "LIGHT", "NORMAL", "MEDIUM",
                                           "SEMI_BOLD", "BOLD", "ULTRA_BOLD",
                                           "EXTRA_BOLD", "BLACK", "EXTRA_BLACK"}:
                            problems.append(f"Font: bad weight '{w}'")
        for c in el:
            if c.tag in ("Group", "PartText", "PartDraw", "PartImage",
                         "Condition", "DigitalClock"):
                dispatch(c)

    for child in scene:
        dispatch(child)

    check_templates(root)

    # Preview time metadata format
    pt = root.find("Metadata[@key='PREVIEW_TIME']")
    if pt is not None and not re.fullmatch(r"\d{2}:\d{2}:\d{2}",
                                          pt.get("value", "")):
        problems.append("Metadata PREVIEW_TIME must be HH:MM:SS")

    return problems


if __name__ == "__main__":
    issues = check(sys.argv[1])
    if issues:
        print(f"FOUND {len(issues)} problem(s):")
        for i in issues:
            print(" -", i)
        sys.exit(1)
    print("OK: watchface.xml passes the WFF v2 structural checks")
