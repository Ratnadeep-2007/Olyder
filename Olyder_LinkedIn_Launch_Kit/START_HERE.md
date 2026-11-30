# Olyder LinkedIn launch kit

Use one story per post. Each folder contains the text to paste, a motion video,
and a static card you can use on its own or as the video thumbnail.

## Suggested order

| Variant | Use it for | Ask readers to do |
| --- | --- | --- |
| [01 · Checkout regression](01-checkout-regression/) | Your first beta post. The broken calculation and the fix are easy to see. | Try Olyder on one AI-assisted PR and tell you where setup got in the way. |
| [02 · ClipVault pilot](02-clipvault-pilot/) | A follow-up about reviewing evidence on a real project. | Share a check they wish their PR report made easier to interpret. |
| [03 · Webhook retry](03-webhook-idempotency/) | A backend-focused follow-up with a synthetic example you ran locally. | Tie a retry or edge-case test to a requirement on their next PR. |

Start with the checkout video. Send the same quickstart privately to the five
pilot testers and record how long each person takes to get a first report.
Ask returning testers whether a teammate used the report on their next PR.

## How to post

1. Copy the text in `post.txt` from the variant you chose.
2. Upload `motion.mp4` as a native LinkedIn video. Select `static.png` as the
   thumbnail if you want the matching cover.
3. For an image-only post, upload `static.png` and use its alt text below.

The videos and cards are 1080 × 1350. The videos are 21.5-second MP4s with
on-screen text and silent playback. Each uses the supplied Olyder logo.
[LinkedIn video uploads](https://www.linkedin.com/help/linkedin/answer/a7494039) · [LinkedIn photo uploads](https://www.linkedin.com/help/linkedin/answer/a527229)

## Static image alt text

- **Checkout.** Olyder card showing a cart that should cost $75 after a 25%
  discount but returns $100 instead.
- **ClipVault.** Olyder card showing a ClipVault GUI build that passed and a
  lifecycle check that failed. The check output showed a Windows policy denial.
- **Webhook retry.** Olyder diagram showing two deliveries of the same event ID
  leading to two ledger entries in a synthetic fixture. The requirement is one
  entry per event.

## Evidence behind the examples

The checkout example comes from the checked-in replay. ClipVault is an early
real-project pilot with a sanitized write-up. The webhook story comes from a
small synthetic Python test that ran locally with Olyder before and after a
fixture fix. The verification in each example used zero model calls.
[Cart replay](https://github.com/Ratnadeep-2007/Olyder/tree/main/examples/demo-app) · [ClipVault case study preview](https://github.com/Ratnadeep-2007/Olyder/blob/docs/beta-pilot-launch/docs/CLIPVAULT_CASE_STUDY.md) · [Olyder quickstart](https://github.com/Ratnadeep-2007/Olyder#quick-start)
