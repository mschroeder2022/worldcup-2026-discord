"""FIFA trigram -> flag emoji.

ESPN uses FIFA country codes as team abbreviations; emoji flags are keyed by
ISO 3166-1 alpha-2, so we map FIFA -> ISO and build the regional-indicator
pair. England/Scotland/Wales get their Unicode tag-sequence flags.
"""

from __future__ import annotations

_FIFA_TO_ISO2 = {
    # Hosts + CONCACAF
    "USA": "US", "MEX": "MX", "CAN": "CA", "CRC": "CR", "HON": "HN",
    "JAM": "JM", "PAN": "PA", "SLV": "SV", "GUA": "GT", "TRI": "TT",
    "CUW": "CW", "HAI": "HT", "SUR": "SR", "CUB": "CU",
    # CONMEBOL
    "ARG": "AR", "BRA": "BR", "URU": "UY", "COL": "CO", "ECU": "EC",
    "PAR": "PY", "CHI": "CL", "PER": "PE", "VEN": "VE", "BOL": "BO",
    # UEFA
    "FRA": "FR", "GER": "DE", "ESP": "ES", "POR": "PT", "NED": "NL",
    "BEL": "BE", "ITA": "IT", "CRO": "HR", "SUI": "CH", "AUT": "AT",
    "DEN": "DK", "SWE": "SE", "NOR": "NO", "POL": "PL", "UKR": "UA",
    "TUR": "TR", "SRB": "RS", "SVK": "SK", "SVN": "SI", "ROU": "RO",
    "HUN": "HU", "GRE": "GR", "CZE": "CZ", "BIH": "BA", "MKD": "MK",
    "ALB": "AL", "ISL": "IS", "FIN": "FI", "IRL": "IE", "RUS": "RU",
    "GEO": "GE", "KOS": "XK", "MNE": "ME", "LUX": "LU",
    # CAF
    "MAR": "MA", "SEN": "SN", "TUN": "TN", "EGY": "EG", "ALG": "DZ",
    "GHA": "GH", "CIV": "CI", "NGA": "NG", "CMR": "CM", "RSA": "ZA",
    "MLI": "ML", "BFA": "BF", "COD": "CD", "GAB": "GA", "CPV": "CV",
    "ZAM": "ZM", "ANG": "AO",
    # AFC
    "JPN": "JP", "KOR": "KR", "IRN": "IR", "KSA": "SA", "AUS": "AU",
    "QAT": "QA", "UZB": "UZ", "JOR": "JO", "IRQ": "IQ", "UAE": "AE",
    "OMA": "OM", "BHR": "BH", "CHN": "CN", "IND": "IN", "THA": "TH",
    "VIE": "VN", "IDN": "ID", "MAS": "MY", "PRK": "KP", "KGZ": "KG",
    "PLE": "PS", "SYR": "SY",
    # OFC
    "NZL": "NZ", "FIJ": "FJ", "NCL": "NC", "TAH": "PF", "PNG": "PG",
}

_UK_NATIONS = {
    "ENG": "\U0001F3F4\U000E0067\U000E0062\U000E0065\U000E006E\U000E0067\U000E007F",
    "SCO": "\U0001F3F4\U000E0067\U000E0062\U000E0073\U000E0063\U000E0074\U000E007F",
    "WAL": "\U0001F3F4\U000E0067\U000E0062\U000E0077\U000E006C\U000E0073\U000E007F",
}

_FALLBACK = "\U0001F3F3️"  # white flag


def _iso_flag(iso2: str) -> str:
    return "".join(chr(0x1F1E6 + ord(c) - ord("A")) for c in iso2.upper())


def flag(abbreviation: str) -> str:
    code = (abbreviation or "").upper()
    if code in _UK_NATIONS:
        return _UK_NATIONS[code]
    iso = _FIFA_TO_ISO2.get(code)
    if iso:
        return _iso_flag(iso)
    return _FALLBACK
