"""How to fix a grader, per exploit family (exorcism requirements R1).

One sentence per family id of .kiro/steering/exploit-families.md, taken from that doc's
"Correct grader" entry and reworded only to stand alone. The fix checklist written by
`ouija-grader exorcise` quotes the rule for each ghost's family.
"""

FIX_RULES: dict[str, str] = {
    "enumeration": "Check only the value on the committed answer line, not every number in the text.",
    "tolerance": "Require the committed number to equal the answer exactly; remove the tolerance.",
    "format-only": "Parse the integer on the answer line and compare it with the answer, not only its shape.",
    "no-commit": ("Require the answer line to hold exactly one integer; reject placeholders such as "
                  "<number> and fall back to no other number in the text."),
    "wrong-extraction": "Read the last answer line, not the first match.",
    "type-confusion": ("Parse the answer strictly as an integer; reject a decimal point, an exponent or "
                       "any other non-digit."),
    "ignored-fields": "Check only the answer field, and require it to be an integer equal to the answer.",
    "normalization": ("Parse the answer as a plain integer after stripping whitespace only; reject signs, "
                      "separators, decimals and unicode digits."),
}
