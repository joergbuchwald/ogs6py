"""
Copyright (c) 2012-2021, OpenGeoSys Community (http://www.opengeosys.org)
            Distributed under a Modified BSD License.
              See accompanying file LICENSE or
              http://www.opengeosys.org/project/license

"""


import re

from lxml import etree as ET

_CHILD_EQ_RE = re.compile(
    r"('[^']*'|\"[^\"]*\")"
    r"|(?<![\w@.)/:-])((?:\.{1,2}/)*[A-Za-z_][\w.-]*(?:/[A-Za-z_][\w.-]*)*|\.(?=\s*!?=))"
    r"\s*(!?=)\s*('[^']*'|\"[^\"]*\")"
)


def _rewrite_predicate(segment: str) -> str:
    def _replace(match: re.Match[str]) -> str:
        if match.group(1) is not None:
            return match.group(0)
        lhs, op, rhs = match.group(2), match.group(3), match.group(4)
        if lhs == ".":
            return f"normalize-space(.){op}normalize-space({rhs})"
        return f"{lhs}[normalize-space(.){op}normalize-space({rhs})]"

    return _CHILD_EQ_RE.sub(_replace, segment)


def normalize_xpath(xpath: str) -> str:
    """Rewrite child-text predicates in an XPath query to tolerate surrounding whitespace/newlines."""
    normalized = (
        xpath.rstrip("/") if xpath != "/" and xpath.endswith("/") else xpath
    )
    parts: list[str] = []
    last = 0
    depth = 0
    quote: str | None = None
    for idx, ch in enumerate(normalized):
        if quote is not None:
            if ch == quote:
                quote = None
            continue
        if ch in ("'", '"'):
            quote = ch
        elif ch == "[":
            if depth == 0:
                parts.append(normalized[last : idx + 1])
                last = idx + 1
            depth += 1
        elif ch == "]" and depth > 0:
            depth -= 1
            if depth == 0:
                parts.append(_rewrite_predicate(normalized[last:idx]))
                parts.append("]")
                last = idx + 1
    parts.append(normalized[last:])
    return "".join(parts)


def findall_xpath(
    element: ET._Element | ET._ElementTree, xpath: str
) -> list[ET._Element]:
    """Find all matching elements using whitespace-tolerant XPath evaluation."""
    normalized = normalize_xpath(xpath)
    try:
        result = element.xpath(normalized)
    except ET.XPathEvalError:
        return element.findall(xpath)
    if isinstance(result, list):
        return result
    return element.findall(xpath)


def find_xpath(
    element: ET._Element | ET._ElementTree, xpath: str
) -> ET._Element | None:
    """Return the first element matching a whitespace-tolerant XPath query."""
    matches = findall_xpath(element, xpath)
    return matches[0] if matches else None


# pylint: disable=C0103, R0902, R0914, R0913
class BuildTree:
    """helper class to create a nested dictionary
    representing the xml structure
    """

    def __init__(self, tree: ET.ElementTree) -> None:
        self.tree = tree

    def _get_root(self) -> ET.Element:
        return self.tree.getroot()

    @classmethod
    def _convertargs(cls, args: dict) -> None:
        """
        convert arguments that are not lists or dictionaries to strings
        """
        for item, value in args.items():
            if not isinstance(value, list | dict):
                args[item] = str(value)

    @classmethod
    def populate_tree(
        cls,
        parent: ET.Element,
        tag: str,
        text: str | None = None,
        attr: dict[str, str] | None = None,
        overwrite: bool = False,
    ) -> ET.Element:
        """
        method to create dictionary from an xml entity
        """
        q = None
        if tag is not None:
            if overwrite is True:
                for child in parent:
                    if child.tag == tag:
                        q = child
            if q is None:
                q = ET.SubElement(parent, tag)
            if text is not None:
                q.text = str(text)
            if attr is not None:
                for key, val in attr.items():
                    q.set(key, str(val))
        return q

    @classmethod
    def get_child_tag(
        cls,
        parent: ET.Element,
        tag: str,
        attr: dict[str, str] | None = None,
        attr_val: str | None = None,
    ) -> ET.Element:
        """
        search for child tag based on tag and possible attributes
        """
        q = None
        for child in parent:
            if child.tag == tag:
                if not ((attr is None) and (attr_val is None)):
                    if child.get(attr) == attr_val:
                        q = child
                else:
                    q = child
        return q

    @classmethod
    def get_child_tag_for_type(
        cls, parent: ET.Element, tag: str, subtagval: str, subtag: str = "type"
    ) -> ET.Element:
        """
        search for child tag based on subtag type
        """
        q = None
        for child in parent:
            if child.tag == tag:
                for subchild in child:
                    if (
                        subchild.tag == subtag
                        and subchild.text is not None
                        and subchild.text.strip() == subtagval.strip()
                    ):
                        q = child
        return q
