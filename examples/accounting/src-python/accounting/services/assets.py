"""Fixed assets: straight-line depreciation, booked once per asset and year.

Full-year convention: the year of acquisition counts a full year (prorata not modelled yet).
"""

from sqlmodel import Session, col, select

from accounting.errors import LedgerError, check_date
from accounting.models import Asset, AssetDepreciation
from accounting.services.journal import LineIn, post


def create_asset(
    s: Session,
    label: str,
    acquired: str,
    cost: int,
    years: int,
    account_code: str = "2183",
) -> Asset:
    check_date(acquired)
    if not label.strip():
        raise LedgerError("an asset needs a label")
    if cost <= 0:
        raise LedgerError("the cost must be positive")
    if not 1 <= years <= 50:
        raise LedgerError("the useful life is 1 to 50 years")
    asset = Asset(
        label=label.strip(),
        acquired=acquired,
        cost=cost,
        years=years,
        account_code=account_code,
    )
    s.add(asset)
    s.commit()
    s.refresh(asset)
    return asset


def depreciation_for(asset: Asset, year: int) -> int:
    """Amount of the asset's depreciation for `year` (0 outside its useful life)."""
    index = year - int(asset.acquired[:4])
    if index < 0 or index >= asset.years:
        return 0
    yearly = asset.cost // asset.years
    if index == asset.years - 1:  # the last year takes the rounding
        return asset.cost - yearly * (asset.years - 1)
    return yearly


def book_depreciation(s: Session, year: str) -> list[int]:
    """Book the year's depreciation of every asset: 681 (expense) / 2813 (accumulated). Returns entry ids."""
    booked = set(
        s.exec(
            select(AssetDepreciation.asset_id).where(AssetDepreciation.year == year)
        ).all()
    )
    entries: list[int] = []
    for asset in s.exec(select(Asset).order_by(col(Asset.id))):
        amount = depreciation_for(asset, int(year))
        if amount == 0 or asset.id in booked:
            continue
        acc_code = {"2183": "2813"}.get(asset.account_code, "2813")
        entry = post(
            s,
            f"{year}-12-31",
            f"Dotation aux amortissements {year} - {asset.label}",
            [LineIn("681", debit=amount), LineIn(acc_code, credit=amount)],
            journal="OD",
        )
        s.add(
            AssetDepreciation(
                asset_id=asset.id, year=year, amount=amount, entry_id=entry.id
            )
        )
        s.commit()
        entries.append(entry.id)
    return entries
