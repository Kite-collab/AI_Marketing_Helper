**Entry ID:** RET-02
**Topic:** Customer Retention
**Subtopic:** Customer Lifetime Value (CLV) — Formula and Calculation; Customer Relationship Management (CRM); Customer Profitability Analysis
**Source:** Marketing Management, 14th ed. — Philip Kotler & Kevin Lane Keller
**Chapter:** Chapter 5 — Creating Long-Term Loyalty Relationships
**Relevant Sections:** "Customer Profitability Analysis," "Measuring Customer Lifetime Value," "Customer Relationship Management"

**Content:**

### Definition
- **Customer Lifetime Value (CLV):** "the net present value of the stream of future profits expected over the customer's lifetime purchases."
- **Customer Relationship Management (CRM):** "the process of carefully managing detailed information about individual customers and all customer 'touch points' to maximize customer loyalty."
- **Customer Profitability Analysis (CPA):** an accounting-based method of analyzing which customers or customer groups are profitable and which are not.

### Purpose
To put an actual number on what a customer relationship is worth over time (CLV), and to give the company a system for managing the individual-level data needed to grow that number and maximize loyalty (CRM) — moving marketing decision-making beyond single-transaction thinking.

### Components / Types

**CLV Formula** (for a not-yet-acquired customer, finite time horizon):

**CLV = Σ (t = 1 to T) [(pₜ − cₜ) × rₜ] / (1 + i)ᵗ − AC**

Where:
- **pₜ** = price paid by the consumer at time *t*
- **cₜ** = direct cost of servicing the customer at time *t*
- **rₜ** = probability of customer repeat purchase/survival (retention rate) at time *t*
- **i** = discount rate
- **AC** = acquisition cost
- **T** = time horizon over which CLV is being estimated

**Simplified infinite-horizon formula** (when margin and retention rate are assumed constant over time):

**CLV = m × [ r / (1 + i − r) ]**

Where **m** = margin (price minus cost) and **r** = retention rate. In plain terms: CLV is the annual margin multiplied by a "margin multiple" that is driven entirely by how high the retention rate is relative to the discount rate. The book notes that when retention rate is high relative to the discount rate, this multiple can be roughly **two-and-a-half times** the annual margin — i.e., a loyal customer can be worth several years' worth of margin, not just one year's.

**Statistics that motivate treating CLV seriously (cited in the chapter):**
- Acquiring a new customer can cost **five times more** than satisfying and retaining a current one.
- The average company loses **10%** of its customers each year.
- A **5-percentage-point reduction** in the customer defection rate can increase profits by **25% to 85%**, depending on the industry.
- Profit rate tends to *increase* over the life of a retained customer — due to increased purchases, referrals, price premiums the customer becomes willing to pay, and reduced servicing costs as the relationship matures.

**Customer Relationship Management (CRM):** built on carefully tracking detailed data at every individual customer "touch point" (any occasion the customer encounters the brand/product), with the explicit goal of maximizing loyalty — i.e., CRM is the *data and process infrastructure* that makes the retention and loyalty-building work described in `retention_and_loyalty.md` actually executable at scale.

### Metrics / Calculations
See CLV formulas above. **Customer Profitability Analysis (CPA)** is typically conducted using activity-based costing tools to determine actual profitability by customer or customer segment — necessary because raw revenue by customer can be misleading if servicing costs differ significantly across customers.

### Decision Criteria
CLV is the number that should govern acquisition spend limits (don't spend more to acquire a customer than their CLV justifies) and retention spend decisions (per `retention_and_loyalty.md`'s Step 3: retain a customer only if the retention cost is lower than their CLV). Because different acquisition methods produce customers with different retention probabilities (rₜ) and margins (pₜ − cₜ), the CLV formula is also the underlying reason discount-driven acquisition tends to produce lower-value customers (see `Customer_Acquisition/customer_acquisition.md`) — a lower effective price (pₜ) and often a lower loyalty/retention rate (rₜ) both directly reduce CLV.

### Relationships
CLV is the quantitative backbone connecting every stage of the chain **acquisition → satisfaction → loyalty → retention → lifetime value**: `Customer_Acquisition/customer_value_acquisition.md` explains what drives initial satisfaction (customer-perceived value), `Customer_Acquisition/customer_acquisition.md` explains how acquisition method affects the resulting CLV, and `retention_and_loyalty.md` explains the operational levers (defection reduction, loyalty-building, win-backs) that keep the retention rate (r) — the single biggest driver of the CLV formula — as high as possible.

### Practical Application
Use the CLV formula (or its simplified infinite-horizon version) to put a real number on "how much is this customer relationship worth," then use that number to set two budget ceilings: how much is reasonable to spend acquiring a customer of this type (acquisition cost, AC, should be well below expected CLV), and how much is reasonable to spend retaining an at-risk customer (per the three-step defection-reduction process). Build the CRM data infrastructure needed to actually track customers at the individual level — without touch-point-level data, neither the CLV calculation nor the loyalty-building levers in `retention_and_loyalty.md` can be executed with any precision.

**Related Concepts:**
CLV & CRM → [[customer_value_acquisition]] (initial satisfaction, driven by customer-perceived value, is the starting input to the retention-rate term in the CLV formula)
CLV & CRM → [[customer_acquisition]] (acquisition method affects both price paid and retention rate — the two biggest CLV drivers)
CLV & CRM → [[retention_and_loyalty]] (the operational levers that keep the retention-rate term of the CLV formula high)
