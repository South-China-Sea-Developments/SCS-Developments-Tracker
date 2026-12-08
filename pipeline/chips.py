"""The base's select chips (ticket 21): the colours and choice lists the Airtable tables share, kept apart from
pipeline.airtable so that the modules which build other tables (pipeline.edits) need not import the workbench
client, which nothing that builds the dataset or the site may know about (tests/test_airtable.py)."""
from __future__ import annotations

from pipeline import schema

SUBREGION_CHOICES = [f"{i} {n}" for i, n in zip(range(1, 11), schema.SUBREGION_NAMES)]
CLAIMANT_COLOURS = {"CN": "redLight2", "VN": "yellowLight2", "PH": "blueLight2", "MY": "greenLight2", "ID": "orangeLight2", "TW": "purpleLight2", "BN": "cyanLight2"}
TYPE_COLOURS = {"declarative": "blueLight2", "demonstrative": "tealLight2", "coercive": "orangeLight2", "force": "redLight2"}
PRECISION_COLOURS = {"day": "greenLight2", "month": "yellowLight2", "year": "orangeLight2"}
SUBREGION_COLOURS = ["grayLight2", "redLight2", "orangeLight2", "yellowLight2", "greenLight2", "tealLight2", "cyanLight2", "blueLight2", "purpleLight2", "pinkLight2"]
DOMAIN_COLOURS = {"domestic": "purpleLight2", "diplomatic": "blueLight2", "physical": "orangeLight2"}
ISSUE_COLOURS = {"military": "redLight2", "administrative": "blueLight2", "energy": "yellowLight2", "fisheries": "tealLight2", "politics": "purpleLight2"}
DYAD_ACTOR_COLOURS = {"C": "redLight2", "V": "yellowLight2", "P": "blueLight2", "M": "greenLight2", "I": "orangeLight2", "R": "purpleLight2"}
DYADS = [a + b for a in "CVPMBIR" for b in "CVPMBIRAU" if a != b]   # actor first; a dyad not listed is typecast into a grey option


def choices(names, colours=None) -> dict:
    """Select options, coloured when a colour map is given (the base's chips, ticket 21)."""
    if colours is None:
        return {"choices": [{"name": n} for n in names]}
    if isinstance(colours, list):
        return {"choices": [{"name": n, "color": c} for n, c in zip(names, colours)]}
    return {"choices": [{"name": n, "color": colours[n] if n in colours else colours.get(n[0], "grayLight2")} for n in names]}
