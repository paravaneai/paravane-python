# Changelog

## 1.0.5

- The SDK no longer follows HTTP redirects, preventing API keys and request data from
  being forwarded. Configure the final API base URL directly. HTTP 3xx responses now
  raise `APIError` with code `unexpected_redirect` without retrying.

## 1.0.4

- Exhausting the five monthly Large previews raises `QuotaExceededError` immediately, even when
  automatic retries are enabled.

The official changelog for **smtpRS** and the **Paravane Python SDK** is maintained here:

https://paravane.io/pages/docs/smtprs/changelog

It provides a consolidated history of product and SDK updates, including:

* smtpRS API changes
* Paravane Python SDK releases
* New features and response fields
* Compatibility and migration guidance
* Bug fixes and deprecations

Use the changelog to review release history, integration-impacting changes, and updates that may affect existing implementations.
