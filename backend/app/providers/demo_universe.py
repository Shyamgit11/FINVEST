"""Fictional companies used by demo mode. None of these is a real issuer.

Tickers end in .SIM so that a simulated price can never be mistaken for a listed security.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class DemoCompany:
    code: str
    name: str
    sector: str
    industry: str
    description: str
    revenue: float  # first simulated quarter, USD millions
    growth: float  # annual revenue growth
    gross_margin: float
    margin_drift: float  # change in gross margin per year
    rnd: float  # share of revenue
    sga: float
    capex: float
    asset_life: float  # years
    inventory_days: float
    debt_to_revenue: float
    payout: float  # dividends as a share of net income
    buyback: float
    beta: float
    idio_vol: float  # annualised
    multiple: float  # opening P/E, or P/S when the company opens with a loss

    @property
    def ticker(self) -> str:
        return f"{self.code}.SIM"


def _c(*args) -> DemoCompany:
    return DemoCompany(*args)


T, H, N, S, D, E, U, M, C, F = (
    "Technology",
    "Healthcare",
    "Industrials",
    "Consumer Staples",
    "Consumer Discretionary",
    "Energy",
    "Utilities",
    "Materials",
    "Communication Services",
    "Financial Services",
)

# fmt: off
COMPANIES: tuple[DemoCompany, ...] = (
    _c("HLDN", "Haldenmoor Semiconductor", T, "Semiconductors", "Designs power-management chips for industrial and automotive customers and outsources most fabrication.", 1450, .16, .56, .006, .17, .10, .06, 6, 95, .18, .10, .25, 1.45, .27, 26),
    _c("QVRA", "Quovarra Software", T, "Application Software", "Sells subscription workflow software to mid-sized manufacturers and logistics operators.", 620, .19, .76, .004, .21, .33, .03, 5, 0, .10, 0, .10, 1.25, .30, 38),
    _c("NTHL", "Nethyl Cloudworks", T, "Cloud Infrastructure", "Runs regional data centres and rents managed computing capacity on multi-year contracts.", 380, .31, .58, .014, .22, .34, .16, 7, 0, .95, 0, 0, 1.65, .40, 7.5),
    _c("OSTR", "Ostrivane Devices", T, "Electronic Equipment", "Makes test-and-measurement instruments for laboratories and electronics producers.", 890, .05, .47, -.002, .10, .20, .04, 8, 110, .45, .35, .15, 1.05, .20, 19),
    _c("VLMR", "Velmarch Therapeutics", H, "Biotechnology", "Develops treatments for rare metabolic conditions; two products are on sale and three are in trials.", 210, .27, .82, .002, .52, .38, .03, 8, 60, .60, 0, 0, .85, .46, 9),
    _c("CRDX", "Cardoxen Medical", H, "Medical Devices", "Manufactures catheter and patient-monitoring systems sold mainly to hospitals.", 1720, .09, .63, .002, .08, .30, .05, 9, 120, .55, .28, .12, .80, .17, 25),
    _c("PHLO", "Phelloria Pharma", H, "Pharmaceuticals", "Produces generic and speciality medicines with plants on three continents.", 2650, .035, .54, -.006, .09, .22, .05, 12, 130, .95, .50, .05, .65, .18, 15),
    _c("BRKH", "Brackhollow Industries", N, "Industrial Machinery", "Builds packaging and material-handling machinery with a large aftermarket service base.", 2380, .06, .36, .003, .03, .14, .04, 11, 85, .60, .35, .20, 1.10, .17, 19),
    _c("AERQ", "Aerquist Aviation Systems", N, "Aerospace", "Supplies landing gear, actuators and maintenance services to commercial and government fleets.", 1960, .10, .30, .006, .05, .09, .05, 12, 115, .90, .25, .10, 1.20, .23, 22),
    _c("LNGR", "Longarrow Freight", N, "Ground Transportation", "Operates contract trucking and rail-linked freight terminals.", 3150, .045, .24, -.003, 0, .08, .09, 10, 5, .55, .30, .10, 1.05, .20, 17),
    _c("MLLD", "Mallowdene Foods", S, "Packaged Foods", "Owns breakfast, snack and chilled meal brands sold through grocery chains.", 4100, .03, .34, -.001, .01, .17, .03, 13, 65, .75, .60, .10, .50, .12, 18),
    _c("TRVN", "Trevannic Beverages", S, "Beverages", "Bottles soft drinks and mineral water under owned and licensed brands.", 2250, .05, .55, .001, .01, .31, .05, 11, 50, .80, .65, .10, .55, .12, 23),
    _c("GRSM", "Grossmere Markets", S, "Food Retail", "Runs discount supermarkets and a growing own-label range.", 9800, .055, .245, .001, 0, .19, .03, 12, 28, .28, .35, .25, .60, .15, 18),
    _c("WNDL", "Wendelin Outfitters", D, "Apparel Retail", "Sells outdoor clothing through its own shops and website.", 1080, .08, .49, -.006, 0, .35, .05, 8, 105, .40, .15, .25, 1.30, .30, 17),
    _c("KRTH", "Karthane Motors", D, "Automobiles", "Makes electric delivery vans and sells charging software to fleet operators.", 740, .34, .13, .018, .12, .14, .11, 9, 70, .70, 0, 0, 1.80, .48, 2.8),
    _c("HVNL", "Havenlock Resorts", D, "Hotels and Leisure", "Owns and manages coastal resorts and conference hotels.", 960, .11, .44, .003, 0, .19, .09, 15, 5, 1.60, .20, .05, 1.40, .26, 21),
    _c("PTRG", "Petrigale Energy", E, "Oil and Gas Production", "Produces natural gas and light oil from onshore fields.", 3900, .025, .39, -.002, 0, .06, .15, 10, 12, .50, .45, .30, 1.00, .28, 11),
    _c("SLNV", "Solenvik Renewables", E, "Renewable Energy", "Develops and operates wind and solar farms under long-term supply contracts.", 540, .17, .66, .004, .02, .12, .34, 22, 8, 3.80, .15, 0, .95, .28, 24),
    _c("ELMW", "Elmwater Utilities", U, "Electric and Water Utilities", "Provides regulated electricity and water services in four regions.", 2050, .04, .57, .001, 0, .09, .22, 28, 15, 3.10, .65, 0, .40, .11, 17),
    _c("CPRX", "Copperax Materials", M, "Metals and Mining", "Mines and refines copper and recovers metals from recycled electronics.", 2700, .055, .33, -.004, .01, .06, .11, 14, 60, .55, .40, .10, 1.25, .30, 13),
    _c("BSLT", "Basaltine Chemicals", M, "Speciality Chemicals", "Formulates coatings and adhesives for construction and transport customers.", 1540, .045, .37, .001, .03, .15, .05, 12, 75, .85, .40, .10, 1.05, .19, 18),
    _c("STLN", "Stellane Networks", C, "Telecommunications", "Provides mobile and fibre connections to households and businesses.", 5200, .02, .57, -.001, .01, .24, .16, 11, 10, 1.70, .60, .05, .60, .14, 12),
    _c("PXFR", "Pixfarrow Media", C, "Interactive Media", "Operates a video community funded by advertising and creator subscriptions.", 830, .21, .66, .003, .20, .24, .07, 5, 0, .12, 0, .20, 1.40, .34, 29),
    _c("FNRD", "Fenridge Payments", F, "Payment Processing", "Processes card and account-to-account payments for merchants in 30 countries.", 1310, .14, .57, .002, .08, .19, .04, 6, 0, .50, .15, .30, 1.15, .23, 27),
)
# fmt: on

BY_TICKER = {c.ticker: c for c in COMPANIES}


@dataclass(frozen=True)
class DemoIndex:
    ticker: str
    name: str
    description: str
    level: float
    drift: float
    beta: float
    idio_vol: float


INDICES: tuple[DemoIndex, ...] = (
    DemoIndex("FVX500.SIM", "FVX 500", "Simulated broad large-company index", 3800, 0.085, 1.00, 0.0),
    DemoIndex("FVXTEC.SIM", "FVX Technology", "Simulated technology index", 11200, 0.12, 1.28, 0.07),
    DemoIndex("FVXSML.SIM", "FVX Small Cap", "Simulated small-company index", 1950, 0.06, 1.12, 0.08),
    DemoIndex(
        "FVXINT.SIM", "FVX International", "Simulated index outside the home market", 2150, 0.05, 0.78, 0.07
    ),
)
INDEX_BY_TICKER = {i.ticker: i for i in INDICES}
