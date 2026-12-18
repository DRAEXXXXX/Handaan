# Handaan — Conceptual Framework (Input–Process–Output Model)

The conceptual framework of **Handaan** follows an **Input–Process–Output (IPO)** model across its three primary actor groups (**Customers**, **Vendors**, and **Administrators**), powered by **Flutter**, **FastAPI**, **Firebase Auth & Firestore**, **SQLAlchemy (SQLite / PostgreSQL)**, **Ollama SLM**, **Xendit Sandbox**, and **Cloudinary**.

## 1. IPO Conceptual Diagram (Mermaid)

```mermaid
flowchart LR
    subgraph INPUTS["INPUTS"]
        direction TB
        CI["<b>Customer Inputs</b><br/>- Account & KYC details<br/>- AI discovery prompts<br/>- Event plans & inquiries<br/>- Direct & quote bookings<br/>- Xendit payments & reviews"]
        VI["<b>Vendor Inputs</b><br/>- Business & permit docs<br/>- Service listings & pricing<br/>- Availability dates<br/>- Quotations & messages<br/>- Fulfillment status updates"]
        AI["<b>Admin Inputs</b><br/>- KYC & vendor decisions<br/>- Service moderation<br/>- Account restrictions<br/>- Support & dispute actions<br/>- Payout & refund decisions"]
    end

    subgraph PROCESS["PROCESSES (Flutter • FastAPI • Firebase • SQL • Ollama SLM • Xendit)"]
        direction TB
        PR["<b>System Processes</b><br/><br/><b>Customer Processes:</b><br/>- Register, sign in & 2FA<br/>- AI-assisted service discovery<br/>- Submit inquiries & direct bookings<br/>- Checkout via Xendit sandbox<br/>- Message vendors & post reviews<br/><br/><b>Vendor Processes:</b><br/>- Submit 5-step vendor application<br/>- Manage services & availability<br/>- Send quotations & fulfill bookings<br/>- Track earnings & payouts<br/><br/><b>Admin & Super Admin Processes:</b><br/>- Verify KYC & vendor applications<br/>- Moderate services & disputes<br/>- Manage accounts, payouts & refunds<br/>- Record append-only audit trails"]
    end

    subgraph OUTPUTS["OUTPUTS"]
        direction TB
        OUT["<b>System Outputs</b><br/><br/><b>Customer Outputs:</b><br/>- Verified account status<br/>- Grounded service recommendations<br/>- Booking & payment confirmations<br/>- Chat, notifications & receipts<br/><br/><b>Vendor Outputs:</b><br/>- Approved vendor storefront<br/>- Accepted bookings & schedules<br/>- Settlement & payout records<br/>- Ratings & customer reviews<br/><br/><b>Admin Outputs:</b><br/>- Moderated marketplace catalog<br/>- Financial & CSV reports<br/>- Sync & reconciliation logs<br/>- Immutable audit trails"]
    end

    CI --> PR
    VI --> PR
    AI --> PR
    PR --> OUT
```
