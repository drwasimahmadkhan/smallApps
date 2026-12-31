# Business Desk

One page that merges the 45 Business web apps into 13 tools: a desk for a small business.

- **Your business details once:** name, address, phone, NTN, email and website are typed once (in *Cards & letterhead*). They start the invoice, quotation, receipt, purchase order, delivery note, salary slip, price list and job advert, and make the business card, letterhead and email signature. Each document's box can still be changed on its own.
- **Tax rate and currency once:** the sales tax on the invoice, the purchase order and the selling price is one figure, and so is the currency on every document.
- **One cost, two answers:** a cost and a target margin give the selling price with packing, fees and tax, and the plain markup and margin side by side.
- **Search box with answers:** `markup 25% on 800`, `cost 800 price 1000`, `volumetric 50x40x30 8 kg`, `loan 50 lakh 16% 3 years`, `roas 50000 200000`, `conversion 250 of 10000`, `qr https://example.com`, `barcode SKU-1`, `business names chai, fresh`, or the name of a tool.
- Documents are shown first, lined up in a fixed-width font, to copy or download. QR codes, barcodes and business cards are shown as a picture too.

Everything is worked out on your device and works offline. What you type is kept in this browser only (a Wi-Fi password for a QR code is not kept).

## Tools and the apps they merge

| Tool | Tabs: apps |
|---|---|
| Invoices & quotes | Invoice: `invoice-generator` · Quotation: `quotation-maker` · Receipt: `receipt-generator` · Project estimate: `freelance-project-estimator` |
| Prices & margins | Price from cost: `pricing-calculator`, `markup-calculator` · Margin by product: `gross-margin-calculator` · Break-even: `unit-economics-calculator` · Price list: `price-list-maker` |
| Customers | Contacts & follow-ups: `customer-list-mini-crm` · Feedback form: `customer-feedback-form-builder` · Churn & lifetime value: `churn-rate-calculator`, `customer-lifetime-value` |
| Marketing & sales | Conversion: `conversion-rate-calculator` · Ad spend: `ad-spend-roi-roas` · Sales commission: `sales-commission-calculator` |
| Stock & orders | Stock list: `inventory-tracker` · Purchase order: `purchase-order-generator` · Delivery note: `delivery-note-generator` |
| Shipping | Courier charges: `shipping-cost-calculator` · Volumetric weight: `volumetric-weight-calculator` |
| Profit & cash | Profit & loss: `profit-and-loss-statement` · Cash flow: `cash-flow-forecast` · Working capital: `working-capital-calculator` · Petty cash: `petty-cash-book` · Business loan: `loan-amortization-for-business` |
| Staff pay & leave | Payroll: `payroll-calculator` · Salary slip: `salary-slip-generator` · Expense claim: `expense-claim-form` · Leave: `employee-leave-tracker` |
| Hiring & meetings | Job advert: `job-description-generator` · Interview scores: `interview-scorecard` · Meeting agenda: `meeting-agenda-builder` |
| Plan a business | Name ideas: `business-name-generator` · Start-up costs: `startup-cost-calculator` · SWOT: `swot-analysis-builder` · Business model canvas: `business-model-canvas` · Lean canvas: `lean-canvas` |
| Cards & letterhead | From your details: `business-card-maker`, `letterhead-maker`, `email-signature-generator` |
| QR & barcodes | QR code: `qr-code-generator` · Barcode: `barcode-generator` |
| Restaurant | Menu: `restaurant-menu-maker` · Table bookings: `table-booking-sheet` |

Every option of every app is on its page, under *Options* where a tab has several cards; nothing is fixed or hidden for good (a test checks this). Boxes that do not matter for the choice made are hidden until they do (the Wi-Fi boxes of a QR code, the cheque number of a cash receipt). Every app fits, so none is left out. Two differ a little from their single page:

- **The card, letterhead and signature** share one accent colour, and the letterhead's NTN line and signer start from your details.
- **The figures on the first page** are rounded to whole rupees; each tool shows them in full.

## How it is built

The sums are not copied: every tool calls the tested `compute` of the single apps in `web/apps/`.

| File | Holds |
|---|---|
| `tools.js` | Which tools there are, which apps each one merges, and `PROFILE`: what a person types once |
| `answer.js` | Answers for the search box |
| `screens.js` | Your business at a glance on the first page |
| `../../shared/suite-core.js`, `suite.js`, `suite.css` | Shared by all suites |
| `index.html` | Made by `npm run gen` in `web/`; do not edit it |

## Test

```bash
cd web && node --test "suites/**/*.test.js"
```
