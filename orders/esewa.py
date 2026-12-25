
import base64
import hashlib
import hmac

import requests

from django.conf import settings


def generate_esewa_signature(data, signed_field_names):
    """
    Generate an eSewa ePay V2 HMAC-SHA256 signature.
    """

    fields = signed_field_names.split(',')

    message_parts = []

    for field in fields:
        field = field.strip()

        if not field or field not in data:
            raise ValueError(
                f"Missing signed field: {field}"
            )

        message_parts.append(
            f"{field}={data[field]}"
        )

    message = ",".join(message_parts)

    signature = hmac.new(
        settings.ESEWA_SECRET_KEY.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256
    ).digest()

    return base64.b64encode(signature).decode("utf-8")


def verify_esewa_signature(data):
    """
    Verify the signature received from eSewa.
    """

    signed_field_names = data.get("signed_field_names")
    received_signature = data.get("signature")

    if not signed_field_names or not received_signature:
        return False

    try:
        expected_signature = generate_esewa_signature(
            data,
            signed_field_names
        )

        return hmac.compare_digest(
            expected_signature,
            received_signature
        )

    except (ValueError, TypeError):
        return False


def check_esewa_transaction_status(
    transaction_uuid,
    total_amount
):
    """
    Ask eSewa directly for the transaction status.

    This function does not mark an order as paid.
    It only returns the response received from eSewa.
    """

    params = {
        "product_code": settings.ESEWA_PRODUCT_CODE,
        "total_amount": str(total_amount),
        "transaction_uuid": transaction_uuid,
    }

    response = requests.get(
        settings.ESEWA_STATUS_URL,
        params=params,
        timeout=15
    )

    response.raise_for_status()

    result = response.json()

    if not isinstance(result, dict):
        raise ValueError(
            "Invalid response received from eSewa."
        )

    return result
