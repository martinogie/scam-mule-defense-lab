# Labelling guide: CFPB complaint stories

<!-- Generated from intel/taxonomy.yaml by `uv run python -m intel.labelling --guide`. Edit the taxonomy, then regenerate; don't edit this file by hand. -->

For each story in `data/labelling/cfpb_batch_01.xlsx`, fill in three columns:

1. **scam_type**: the one type below that fits best (dropdown).
2. **mule_recruitment**: yes or no (dropdown), explained at the end.
3. **confidence**: `sure` or `unsure`. Use `unsure` freely; it's useful information.

Add a **note** when a story was hard to call. Judge only what the story says; don't guess beyond it. Personal details appear as XXXX (removed by the CFPB).

## Scam types

| scam_type | Name | Definition |
|---|---|---|
| `investment` | Investment scam | The victim is persuaded to "invest" (often crypto, trading apps or fake platforms) and pays money they never get back. Includes "pig butchering": a friendship or romance first, then a fake crypto platform takes the money (see the tie-breaks). |
| `romance` | Romance scam | Someone builds a fake relationship (dating app, social media) and then asks for money directly: emergencies, travel, gifts, customs or medical fees. If the money instead goes into a fake investment platform, it is investment ("pig butchering"). |
| `impersonation_government` | Government impersonation | The scammer pretends to be a government body (IRS, Social Security, police, courts) and demands payment or "protection" of the victim's money. |
| `impersonation_bank` | Bank impersonation | The scammer pretends to be the victim's own bank (its fraud team, often by phone or text) and talks them into moving money to a "safe account" or sharing codes. |
| `impersonation_business` | Business impersonation | The scammer pretends to be a well-known company other than the victim's bank (Amazon, a utility, a delivery firm) and asks for payment or account access. |
| `purchase_non_delivery` | Purchase scam (paid, never received) | The victim pays for goods, rentals, tickets or pets that don't exist or never arrive, usually through online marketplaces or social media. |
| `job` | Job scam | A fake job or task offer: the victim pays upfront fees, buys equipment, or "advances" money for tasks and is never paid back. |
| `tech_support` | Tech support scam | A fake computer or account "support" agent (pop-up, cold call) gets remote access or payment to fix a problem that doesn't exist. |
| `invoice_redirection_bec` | Invoice redirection / business email compromise | A business (or a home buyer) receives fake or hijacked emails that change payment details, so a genuine invoice or deposit is paid to the criminal's account. |
| `other_scam` | Other scam | Clearly a scam where the victim was tricked into paying, but none of the types above fits: prize and lottery scams, family-emergency ("grandparent") scams, extortion, fake debts. |
| `unauthorised_fraud` | Unauthorised fraud (stolen card or login, not a scam) | Money taken WITHOUT the customer's agreement: stolen or copied card, account takeover, someone else using their login. The customer didn't send it, so it's not a scam. |
| `not_a_scam` | Not a scam or fraud | The complaint isn't about a scam or fraud at all: fees, a frozen account, slow transfers, a dispute with a real seller, customer service. |

## When a story fits more than one type

Apply these rules in order; the first one that applies wins.

1. Who sent the money? If the CRIMINAL sent it (card stolen, account taken over, or the customer was tricked into sharing a one-time code or login and the criminal then moved the money), it is unauthorised_fraud: Regulation E applies and the bank usually refunds. If the customer was talked into sending the money THEMSELVES, it is the matching scam type (often an impersonation type): no refund right under today's US rules.
   - *Example:* A caller "from the bank's fraud team" asks for the code just texted to the customer. The customer reads it out, and the caller logs in and sends $4,000 to an unknown account. → **`unauthorised_fraud`**. The criminal made the transfer using the stolen code.
   - *Example:* A caller "from the bank's fraud team" says the account is compromised and tells the customer to move $4,000 to a new "safe account". The customer makes the transfer. → **`impersonation_bank`**. The customer sent the money themselves after being deceived.
2. Classify by the lie that got the money, not by how the contact started or what the money was spent on.
   - *Example:* A fake bank caller persuades the customer to move savings into a crypto wallet "for protection", which the caller controls. → **`impersonation_bank`**. The lie that got the money was "I am your bank".
   - *Example:* "Pig butchering": someone met on a dating app builds a romance over weeks, then guides the victim to a fake crypto trading platform that shows big gains until withdrawals are blocked. → **`investment`**. The money went into a fake investment platform; the romance was only the approach.
   - *Example:* A partner met online, never seen in person, asks for $2,500 for an emergency hospital bill. → **`romance`**. The money was asked for directly through the relationship.
3. Fake invoices or changed payment details for a business or a home deposit are invoice_redirection_bec, even if the email looked like it came from a known company.
   - *Example:* A small business pays a supplier's invoice to "new bank details" sent in an email that looked like the supplier's; the real supplier was never paid. → **`invoice_redirection_bec`**. Genuine payment, redirected by changed details.
4. If it is clearly a scam but none of the named types fits, use other_scam.
5. If unsure whether it is a scam at all, use not_a_scam and mark confidence "unsure".

## mule_recruitment (yes / no)

**Was the victim used to receive money and pass it on to someone else?** The complainant was used as a money mule: asked to receive payments into their own account and forward them (often disguised as a job, a "payment processing" role, or a favour for an online partner). Recorded as yes or no, whatever the scam type.

Answer `no` when the story doesn't say so. This is separate from the scam type: a fake job that turns the victim into a mule is `job` with mule_recruitment `yes`.
