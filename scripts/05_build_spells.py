"""Build each user's FIRST subscription spell for survival analysis.

Output: data/processed/subscription_spells.parquet, one row per user.

Spell rules (same logic as KKBox's churn labeller, data/raw/WSDMChurnLabeller.scala):
  * Start: the user's first paid transaction (actual_amount_paid > 0, not a cancellation,
    valid expiry date on or after the payment date).
  * The plan runs until its expiry date. A later non-cancel transaction made before the
    expiry + 30 days renews it (expiry moves out to the latest expiry). A cancellation pulls
    the expiry date earlier, as in the labeller.
  * Event (churn, event = 1): the first expiry with no renewal within 30 days. The churn
    date is that expiry date.
  * Censored (event = 0): still subscribed, or not yet known. Data ends 2017-03-31, so an
    expiry can only be judged if expiry + 30 days <= 2017-03-31, i.e. expiry <= 2017-03-01.
    Spells still running at 2017-03-01 are censored at 2017-03-01.

Left truncation: data starts 2015-01-01, so users who were already subscribers look "new"
in Jan-Mar 2015. Only users whose first paid transaction is on/after 2015-04-01 (and who have
no paid transaction before that) are kept.

Baseline covariates are fixed at spell start: first transaction (auto-renew, discount, plan
length, price, payment method), member profile (registration channel, city, age, gender), and
listening in the calendar month of the first payment (user_month_logs).

    .venv/bin/python scripts/05_build_spells.py
"""

import time

import numpy as np
import pandas as pd

from _common import PROCESSED, connect, load_config

DATA_END = np.datetime64("2017-03-31")
CENSOR_DATE = DATA_END - np.timedelta64(30, "D")      # 2017-03-01: last expiry we can judge
MIN_START = "2015-04-01"
EPOCH = np.datetime64("1970-01-01")


def main():
    t0 = time.time()
    cfg = load_config()
    con = connect(read_only=True)
    con.execute("SET enable_progress_bar=false")

    # All transactions of users whose first paid payment is on/after MIN_START, sorted in the
    # labeller's order (date, then plan signature descending, subscription before cancellation).
    tx = con.execute(f"""
        WITH eligible AS (
            SELECT msno FROM transactions
            WHERE is_cancel = 0 AND actual_amount_paid > 0
            GROUP BY msno HAVING min(transaction_date) >= DATE '{MIN_START}'
        )
        SELECT t.msno, t.transaction_date, t.membership_expire_date AS raw_expire,
               CASE WHEN t.membership_expire_date BETWEEN DATE '2015-01-01' AND DATE '2020-01-01'
                    THEN t.membership_expire_date END AS expire_date,
               t.is_cancel, t.actual_amount_paid, t.plan_list_price, t.payment_plan_days,
               t.payment_method_id, t.is_auto_renew
        FROM transactions t JOIN eligible USING (msno)
        ORDER BY t.msno, t.transaction_date,
                 t.plan_list_price::VARCHAR || t.payment_plan_days::VARCHAR || t.payment_method_id::VARCHAR DESC,
                 t.is_cancel,
                 CASE WHEN t.is_cancel = 0 THEN t.membership_expire_date END,
                 CASE WHEN t.is_cancel = 1 THEN t.membership_expire_date END DESC
    """).df()
    print(f"{len(tx):,} transactions for {tx.msno.nunique():,} eligible users ({time.time()-t0:.0f}s)")

    # Plain arrays (days since 1970) for a fast single pass.
    user = pd.factorize(tx.msno)[0]
    tdate = (tx.transaction_date.values.astype("datetime64[D]") - EPOCH).astype(np.int64)
    exp = tx.expire_date.values.astype("datetime64[D]")
    exp_ok = ~np.isnat(exp)
    expd = np.where(exp_ok, (exp - EPOCH).astype(np.int64), -1)
    raw_exp = tx.raw_expire.values.astype("datetime64[D]")
    rawd = np.where(np.isnat(raw_exp), -1, (raw_exp - EPOCH).astype(np.int64))
    cancel = tx.is_cancel.values.astype(bool)
    paid = tx.actual_amount_paid.values > 0
    censor_day = int((CENSOR_DATE - EPOCH).astype(np.int64))
    # Python lists are much faster than numpy scalars in a plain loop
    tdate, expd, rawd, exp_ok, cancel, paid = (x.tolist() for x in (tdate, expd, rawd, exp_ok, cancel, paid))

    starts = np.flatnonzero(np.r_[True, user[1:] != user[:-1]])
    ends = np.r_[starts[1:], len(user)]
    out_start_idx, out_start, out_end, out_event, out_renewals = [], [], [], [], []

    for s, e in zip(starts.tolist(), ends.tolist()):
        i = s
        # first paid, non-cancel transaction with a valid expiry
        while i < e and not (paid[i] and not cancel[i] and exp_ok[i] and expd[i] >= tdate[i]):
            i += 1
        if i == e:
            continue
        start_i, start = i, tdate[i]
        cov = expd[i]
        renewals, event, end = 0, None, None
        for j in range(i + 1, e):
            if tdate[j] - cov >= 30:               # nothing renewed it within 30 days of expiry
                event, end = 1, cov
                break
            if cancel[j]:
                if 0 <= rawd[j] < cov:             # cancellation pulls the expiry earlier
                    cov = rawd[j]
            elif exp_ok[j] and expd[j] > cov:      # renewal extends the plan
                cov = expd[j]
                renewals += 1
        if event is None:
            if cov <= censor_day:                  # expired, and 30 days passed with no renewal
                event, end = 1, cov
            else:
                event, end = 0, censor_day
        if end < start:                            # cancelled straight away
            end = start
        out_start_idx.append(start_i); out_start.append(start); out_end.append(end)
        out_event.append(event); out_renewals.append(renewals)
    print(f"Spells built ({time.time()-t0:.0f}s)")

    idx = np.array(out_start_idx)
    first = tx.iloc[idx].reset_index(drop=True)
    spells = pd.DataFrame({
        "msno": first.msno,
        "start_date": EPOCH + np.array(out_start).astype("timedelta64[D]"),
        "end_date": EPOCH + np.array(out_end).astype("timedelta64[D]"),
        "event": np.array(out_event, dtype=np.int8),
        "renewals": np.array(out_renewals, dtype=np.int32),
    })
    spells["duration_days"] = (spells.end_date - spells.start_date).dt.days
    spells["duration_months"] = spells.duration_days / 30.4375

    inr = float(cfg["currency"]["inr_per_ntd"])
    days = first.payment_plan_days.clip(lower=1)
    spells["first_auto_renew"] = first.is_auto_renew.astype(np.int8)
    spells["first_discount"] = ((first.actual_amount_paid < first.plan_list_price)
                                & (first.plan_list_price > 0)).astype(np.int8)
    spells["first_plan_days"] = first.payment_plan_days
    spells["first_price_inr_month"] = np.where(first.payment_plan_days >= 30,
                                               first.actual_amount_paid * inr * 30 / days,
                                               first.actual_amount_paid * inr)
    spells["first_payment_method_id"] = first.payment_method_id
    con.register("spells_df", spells)

    # Member profile + listening in the month of the first payment; group levels as in step 4.
    full = con.execute("""
        WITH top_pay AS (
            SELECT first_payment_method_id AS pm FROM spells_df
            GROUP BY 1 ORDER BY count(*) DESC LIMIT 10),
        top_city AS (
            SELECT m.city FROM spells_df s JOIN members m USING (msno)
            GROUP BY 1 ORDER BY count(*) DESC LIMIT 10)
        SELECT s.*,
            CASE WHEN s.first_payment_method_id = 41 THEN 'method 41'
                 WHEN s.first_payment_method_id = 38 THEN 'method 38'
                 WHEN s.first_payment_method_id IN (SELECT pm FROM top_pay) THEN 'other common'
                 ELSE 'rare' END AS payment_group,
            CASE WHEN s.first_plan_days < 30 THEN '<30 days'
                 WHEN s.first_plan_days <= 31 THEN '30-31 days'
                 ELSE '32+ days' END AS plan_group,
            CASE WHEN s.first_price_inr_month < 100 THEN 'Rs <100'
                 WHEN s.first_price_inr_month < 119 THEN 'Rs 100-118'
                 WHEN s.first_price_inr_month < 120 THEN 'Rs 119'
                 ELSE 'Rs 120+' END AS price_group,
            coalesce('via ' || m.registered_via, 'not in members') AS registered_via,
            CASE WHEN m.city IS NULL THEN 'not in members'
                 WHEN m.city = 1 THEN 'city 1'
                 WHEN m.city IN (SELECT city FROM top_city) THEN 'other top-10 city'
                 ELSE 'other city' END AS city_group,
            CASE WHEN m.bd_clean IS NULL THEN 'missing'
                 WHEN m.bd_clean < 18 THEN '10-17' WHEN m.bd_clean < 25 THEN '18-24'
                 WHEN m.bd_clean < 35 THEN '25-34' WHEN m.bd_clean < 45 THEN '35-44'
                 ELSE '45+' END AS age_group,
            coalesce(m.gender, 'missing') AS gender,
            coalesce(u.active_days, 0) AS m0_active_days,
            least(coalesce(u.active_days, 0)
                  / (date_diff('day', s.start_date, last_day(s.start_date)) + 1), 1.0) AS m0_active_share,
            u.completion_rate AS m0_completion_rate,
            u.share_skips AS m0_skip_share,
            (u.msno IS NULL)::INT AS m0_no_logs
        FROM spells_df s
        LEFT JOIN members m USING (msno)
        LEFT JOIN user_month_logs u ON u.msno = s.msno AND u.month = date_trunc('month', s.start_date)
    """).df()

    out = PROCESSED / "subscription_spells.parquet"
    full.to_parquet(out, index=False)
    print(f"{len(full):,} spells, churn events {full.event.mean():.1%}, "
          f"median observed duration {full.duration_months.median():.1f} months -> {out.name}")
    print(f"Total {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
