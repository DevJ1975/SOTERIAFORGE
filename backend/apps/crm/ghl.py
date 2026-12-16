"""A small GoHighLevel (LeadConnector) API client: contacts, tags, notes, opportunities.

Authenticates with a Private Integration Token for one sub-account (location). Docs:
https://marketplace.gohighlevel.com/docs/ (API version pinned by `GHL_API_VERSION`).
"""

from dataclasses import dataclass
from urllib.parse import urlencode

import requests
from django.conf import settings


class GhlError(Exception):
    """A failed call. `status` is the HTTP status, or 0 for a transport error.

    `detail` is the start of GHL's own error text, for telling a rate limit from a
    bad request. It is kept out of the message so logs don't carry reply bodies.
    """

    def __init__(self, message: str, status: int = 0, detail: str = ""):
        super().__init__(message)
        self.status = status
        self.detail = detail


@dataclass
class Contact:
    email: str
    name: str = ""
    phone: str = ""
    company: str = ""
    source: str = "Soteria Forge"


class Client:
    def __init__(self, session: requests.Session | None = None):
        self.session = session or requests.Session()
        self.base = settings.GHL_API_BASE.rstrip("/")
        self.location = settings.GHL_LOCATION_ID

    def _call(
        self,
        method: str,
        path: str,
        body: dict | None = None,
        params: dict | None = None,
        *,
        files=None,
        data=None,
    ) -> dict:
        try:
            response = self.session.request(
                method,
                f"{self.base}{path}",
                json=body,
                params=params,
                files=files,
                data=data,
                headers={
                    "Authorization": f"Bearer {settings.GHL_TOKEN}",
                    "Version": settings.GHL_API_VERSION,
                    "Accept": "application/json",
                },
                timeout=(5, 30),
                allow_redirects=False,
            )
        except requests.RequestException as error:
            raise GhlError(f"transport: {type(error).__name__}") from error
        if response.status_code >= 300:
            raise GhlError(
                f"HTTP {response.status_code} on {method} {path}",
                response.status_code,
                (getattr(response, "text", "") or "")[:200],
            )
        try:
            return response.json() if response.content else {}
        except ValueError as error:
            raise GhlError(f"non-JSON reply on {method} {path}", response.status_code) from error

    def upsert_contact(self, contact: Contact) -> str:
        """Create or update the contact matched by email; returns its id.

        Tags are left alone here (upsert would replace them all); use `add_tags`.
        """
        body = {"locationId": self.location, "email": contact.email, "source": contact.source}
        if contact.name:
            body["name"] = contact.name
        if contact.phone:
            body["phone"] = contact.phone
        if contact.company:
            body["companyName"] = contact.company
        data = self._call("POST", "/contacts/upsert", body)
        try:
            return data["contact"]["id"]
        except (KeyError, TypeError) as error:
            raise GhlError("contact upsert reply has no contact id") from error

    def add_tags(self, contact_id: str, tags: list[str]) -> None:
        if tags:
            self._call("POST", f"/contacts/{contact_id}/tags", {"tags": tags})

    def add_note(self, contact_id: str, body: str) -> None:
        if body.strip():
            self._call("POST", f"/contacts/{contact_id}/notes", {"body": body})

    def upsert_opportunity(
        self,
        *,
        contact_id: str,
        pipeline_id: str,
        stage_id: str,
        name: str,
        value: float | None = None,
        opportunity_id: str = "",
    ) -> str:
        body = {
            "locationId": self.location,
            "pipelineId": pipeline_id,
            "pipelineStageId": stage_id,
            "contactId": contact_id,
            "name": name[:255],
            "status": "open",
        }
        if opportunity_id:
            body["id"] = opportunity_id
        if value is not None:
            body["monetaryValue"] = value
        data = self._call("POST", "/opportunities/upsert", body)
        try:
            return data["opportunity"]["id"]
        except (KeyError, TypeError) as error:
            raise GhlError("opportunity upsert reply has no opportunity id") from error

    def find_contact(self, email: str) -> str:
        """The id of the contact with this email, or "" when there is none."""
        data = self._call(
            "GET",
            "/contacts/search/duplicate?"
            + urlencode({"locationId": self.location, "email": email}),
        )
        contact = data.get("contact") or {}
        return str(contact.get("id") or "")

    def send_email(
        self,
        contact_id: str,
        *,
        to: str,
        email_from: str,
        subject: str,
        html: str,
        text: str = "",
        attachments: list[str] | None = None,
    ) -> str:
        """Send one email to a contact through LC Email; returns GHL's message id.

        Needs the token scope conversations/message.write.
        """
        body = {
            "type": "Email",
            "contactId": contact_id,
            "emailTo": to,
            "emailFrom": email_from,
            "subject": subject,
            "html": html,
        }
        if text:
            body["message"] = text
        if attachments:
            body["attachments"] = attachments
        data = self._call("POST", "/conversations/messages", body)
        return str(data.get("emailMessageId") or data.get("messageId") or "")

    def get_email(self, email_message_id: str) -> dict:
        """One sent email's record, including its delivery `status` (delivered, opened,
        bounced, failed...). Needs the token scope conversations/message.readonly.
        """
        data = self._call("GET", f"/conversations/messages/email/{email_message_id}")
        return data.get("emailMessage") or data

    def upload_attachments(self, contact_id: str, files: list[tuple[str, bytes, str]]) -> list[str]:
        """Upload files (name, bytes, mimetype) for a message; returns their URLs."""
        data = self._call(
            "POST",
            "/conversations/messages/upload",
            files=[("fileAttachment", (name, body, mimetype)) for name, body, mimetype in files],
            data={"contactId": contact_id, "locationId": self.location},
        )
        uploaded = data.get("uploadedFiles") or {}
        urls = list(uploaded.values()) if isinstance(uploaded, dict) else list(uploaded)
        urls = [url for url in urls if isinstance(url, str) and url.startswith("https://")]
        if len(urls) != len(files):
            raise GhlError("attachment upload reply has no file URLs")
        return urls

    def delete_contact(self, contact_id: str) -> None:
        try:
            self._call("DELETE", f"/contacts/{contact_id}")
        except GhlError as error:
            if error.status not in (404, 410):  # already gone is done
                raise

    def list_orders(self, *, payment_status: str, start: str, offset: int = 0, limit: int = 100):
        """One page of the location's orders with this payment status since `start`."""
        data = self._call(
            "GET",
            "/payments/orders",
            params={
                "altId": self.location,
                "altType": "location",
                "paymentStatus": payment_status,
                "startAt": start,
                "offset": offset,
                "limit": limit,
            },
        )
        return data.get("data") or [], int(data.get("totalCount") or 0)

    def get_order(self, order_id: str) -> dict:
        return self._call(
            "GET",
            f"/payments/orders/{order_id}",
            params={"altId": self.location, "altType": "location"},
        )

    def list_invoices(self, *, status: str, start: str, offset: int = 0, limit: int = 100):
        """One page of the location's invoices with this status issued since `start`."""
        data = self._call(
            "GET",
            "/invoices/",
            params={
                "altId": self.location,
                "altType": "location",
                "status": status,
                "startAt": start,
                "offset": offset,
                "limit": limit,
            },
        )
        return data.get("invoices") or [], int(data.get("total") or 0)
