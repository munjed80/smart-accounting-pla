"""Customer, PDF and email checks using the real renderer and a fake provider."""
from base64 import b64decode
from datetime import date
from io import BytesIO
from unittest.mock import patch

import pytest
import pytest_asyncio
from sqlalchemy import select, func
from app.models.accounting import ChartOfAccount
from app.models.ledger import JournalEntry
from pypdf import PdfReader

API = "/api/v1/zzp"


@pytest_asyncio.fixture(autouse=True)
async def invoice_accounts(db_session, test_administration):
    for code, kind in [("1300", "ASSET"), ("1700", "LIABILITY"), ("8000", "REVENUE")]:
        db_session.add(ChartOfAccount(
            administration_id=test_administration.id, account_code=code,
            account_name=code, account_type=kind, is_active=True,
        ))
    await db_session.commit()


def confirmation(invoice, email):
    fields = ("customer_id", "status", "updated_at", "total_cents")
    return {**{field: invoice[field] for field in fields}, "email": email}


@pytest.mark.asyncio
async def test_customer_to_pdf_and_delivery(async_client, auth_headers, db_session):
    client = async_client
    customer = await client.post(f"{API}/customers", headers=auth_headers, json={"name": "Studio Utrecht"})
    assert customer.status_code == 201, customer.text
    customer_id = customer.json()["id"]
    payload = {
        "customer_id": customer_id,
        "issue_date": date.today().isoformat(),
        "lines": [{"description": "Webdesign", "quantity": 1, "unit_price_cents": 1999, "vat_rate": 21}],
    }
    created = await client.post(f"{API}/invoices", headers=auth_headers, json=payload)
    assert created.status_code == 201, created.text
    draft = created.json()
    assert draft["total_cents"] == 2419
    url = f"{API}/invoices/{draft['id']}"
    with patch("app.api.v1.zzp_invoices.email_service") as mail:
        send = mail.client.Emails.send
        send.return_value = {"id": "test-provider-id"}
        missing = await client.post(f"{url}/send", headers=auth_headers)
        assert missing.status_code == 400
        address = "studio@example.com"
        updated = await client.put(f"{API}/customers/{customer_id}", headers=auth_headers, json={"email": address})
        assert updated.status_code == 200
        review = confirmation(draft, address)
        for changes in ({"email": "old@example.com"}, {"total_cents": 2000}, {"updated_at": "2020-01-01T00:00:00Z"}):
            stale = await client.post(f"{url}/send", headers=auth_headers, json={**review, **changes})
            assert stale.status_code == 409
        changed = await client.put(url, headers=auth_headers, json={
            "lines": [{**payload["lines"][0], "description": "Webdesign Utrecht"}],
        })
        assert changed.status_code == 200
        assert (await client.post(f"{url}/send", headers=auth_headers, json=review)).status_code == 409
        review = confirmation(changed.json(), address)
        send.assert_not_called()
        sent = await client.post(f"{url}/send", headers=auth_headers, json=review)
        assert sent.status_code == 200, sent.text
        assert sent.json()["status"] == "sent"
        duplicate = await client.post(f"{url}/send", headers=auth_headers, json=review)
        assert duplicate.status_code == 409
        send.assert_called_once()
        assert await db_session.scalar(select(func.count(JournalEntry.id))) == 1
        message = send.call_args.args[0]
        assert message["to"] == [address]
        assert "€ 24,19" in message["text"]
        attachment, = message["attachments"]
        assert attachment["filename"].endswith(".pdf")
        downloaded = await client.get(f"{url}/pdf", headers=auth_headers)
        assert downloaded.status_code == 200
        for data in (downloaded.content, b64decode(attachment["content"])):
            text = " ".join(page.extract_text() for page in PdfReader(BytesIO(data)).pages)
            for value in (draft["invoice_number"], "Studio Utrecht", "Webdesign", "24,19"):
                assert value in text


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["no_id", "exception", "pdf", "unconfigured"])
async def test_send_failure_preserves_draft(async_client, auth_headers, test_customer, failure, db_session):
    created = await async_client.post(f"{API}/invoices", headers=auth_headers, json={
        "customer_id": str(test_customer.id), "issue_date": date.today().isoformat(),
        "lines": [{"description": "Work", "quantity": 1, "unit_price_cents": 1000, "vat_rate": 21}],
    })
    url = f"{API}/invoices/{created.json()['id']}"
    with patch("app.api.v1.zzp_invoices.email_service") as mail, patch(
        "app.api.v1.zzp_invoices.render_invoice_pdf", return_value=b"%PDF-test"
    ) as render:
        send = mail.client.Emails.send
        send.return_value = {}
        if failure == "exception":
            send.side_effect = RuntimeError("private provider details")
        elif failure == "pdf":
            render.side_effect = RuntimeError("render failed")
        elif failure == "unconfigured":
            mail.client = None
        response = await async_client.post(f"{url}/send", headers=auth_headers)
        assert response.status_code == (503 if failure == "unconfigured" else 500), response.text
        assert "private provider details" not in response.text
        if failure in ("pdf", "unconfigured"):
            send.assert_not_called()
        current = await async_client.get(url, headers=auth_headers)
        assert current.json()["status"] == "draft"
        assert await db_session.scalar(select(func.count(JournalEntry.id))) == 0


@pytest.mark.asyncio
async def test_resend_paid_keeps_payment_and_skips_posting(async_client, auth_headers, test_invoice_sent, db_session):
    test_invoice_sent.status = "paid"
    test_invoice_sent.amount_paid_cents = test_invoice_sent.total_cents
    await db_session.commit()
    await db_session.refresh(test_invoice_sent)
    url = f"{API}/invoices/{test_invoice_sent.id}"
    with patch("app.api.v1.zzp_invoices.email_service") as mail, patch("app.api.v1.zzp_invoices.sync_invoice") as post:
        mail.client.Emails.send.return_value = {"id": "copy-id"}
        response = await async_client.post(f"{url}/send", headers=auth_headers)
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "paid"
        assert response.json()["amount_paid_cents"] == test_invoice_sent.total_cents
        post.assert_not_awaited()
