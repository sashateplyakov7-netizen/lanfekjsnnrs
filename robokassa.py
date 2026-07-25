from __future__ import annotations

import hashlib
import random
import time
from urllib.parse import quote, urlencode

import aiohttp

from musicbot.config import get_settings
from musicbot.logging_setup import get_logger

log = get_logger("robokassa")


async def create_robokassa_invoice(
    user_id: int,
    amount: int = 200,
    description: str = "Premium подписка",
    discount_percent: int = 0,
) -> tuple[str, str, int]:
    settings = get_settings()
    if discount_percent > 0:
        amount = int(amount * (100 - discount_percent) / 100)
        if amount < 1:
            amount = 1

    invoice_id = f"{user_id}_{int(time.time())}_{random.randint(1000, 9999)}"
    amount_str = f"{amount:.2f}"

    sign_str = (
        f"{settings.robokassa_login}:{amount_str}:{invoice_id}:"
        f"{settings.robokassa_secret_key1}"
    )
    signature = hashlib.md5(sign_str.encode()).hexdigest()

    params = {
        "MerchantLogin": settings.robokassa_login,
        "OutSum": amount_str,
        "InvId": invoice_id,
        "Description": f"{description} - {amount}₽",
        "SignatureValue": signature,
        "Culture": "ru",
        "Encoding": "utf-8",
        "IsTest": settings.robokassa_is_test,
    }
    if settings.robokassa_result_url:
        params["ResultURL"] = settings.robokassa_result_url

    base_url = "https://auth.robokassa.ru/Merchant/Index.aspx"
    pay_url = base_url + "?" + urlencode(params, quote_via=quote)
    return pay_url, invoice_id, amount


async def check_robokassa_payment(invoice_id: str) -> bool:
    settings = get_settings()
    try:
        sign_str = (
            f"{settings.robokassa_login}:{invoice_id}:{settings.robokassa_secret_key2}"
        )
        signature = hashlib.md5(sign_str.encode()).hexdigest()
        params = {
            "MerchantLogin": settings.robokassa_login,
            "InvoiceID": invoice_id,
            "Signature": signature,
            "Format": "json",
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.robokassa.ru/op/GetState",
                data=params,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                data = await resp.json()
                return data.get("State") == 1
    except Exception as e:
        log.error("robokassa_check_error", invoice_id=invoice_id, error=str(e))
        return False
