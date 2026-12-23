# dir: tests/unit
import asyncio
import pytest
from sqlalchemy import event
from lnbits.core.crud.payments import get_payments
from lnbits.core.crud.wallets import create_wallet
from lnbits.core.db import db
from lnbits.core.models.wallets import WalletType
from lnbits.core.services import create_user_account
from lnbits.core.services.fiat_providers import record_cash_payment
from probe_kit import acall

pytestmark = pytest.mark.anyio


@pytest.fixture
async def wallet(app, mocker):
    mocker.patch("lnbits.utils.exchange_rates.get_fiat_rate_satoshis", mocker.AsyncMock(return_value=1000))
    owner = await create_user_account()
    return await create_wallet(user_id=owner.id, wallet_type=WalletType.FIAT, currency="EUR")


async def _outcome(wallet, notify):
    async def look():
        rows = await get_payments(wallet_id=wallet.id)
        return {"saved": len(rows), "notified": notify.call_count, "status": [str(p.status) for p in rows]}
    await acall("after", look)


@pytest.mark.parametrize("cancel", ["never", "before", "during commit"])
async def test_cash(wallet, mocker, cancel):
    notify = mocker.patch("lnbits.task_manager.task_manager.internal_invoice_queue.put_nowait")
    task = asyncio.create_task(record_cash_payment(wallet, amount=5, unit="EUR", memo="Coffee"))
    engine = db.engine.sync_engine
    on_commit = lambda conn: task.cancel()
    if cancel == "before":
        task.cancel()
    if cancel == "during commit":
        event.listen(engine, "commit", on_commit)

    async def wait():
        p = await task
        return str(p.status)
    try:
        await acall("record", wait)
        await asyncio.sleep(0.3)
    finally:
        if cancel == "during commit":
            event.remove(engine, "commit", on_commit)
    await _outcome(wallet, notify)
