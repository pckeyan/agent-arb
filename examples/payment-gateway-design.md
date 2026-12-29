# Payment Gateway: design document

Tier: 2, shared platform service used by every checkout.

## Purpose

The payment gateway authorises and captures card payments for internal services. It is the system of record for payment tokens and payment status.

## Vault and tokenisation

Card numbers are exchanged for payment tokens in the vault, which runs inside the cardholder data environment. Callers receive a token and never store the primary account number.

## Interfaces

The authorise route accepts calls only from workloads in the trust domain orders.internal over mutual TLS. Settlement results are published to the `payment.settled` topic for any consumer that needs payment status.

Authorise responds within 1.5 seconds at p99, with a 99.5 percent availability objective over 28 days.

## Operations

The gateway runs in a single region across two availability zones. The payments on-call rotation owns alerts and runbooks.
