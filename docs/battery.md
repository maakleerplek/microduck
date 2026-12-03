# Battery sourcing (amazon.de)

Listings were opened on amazon.de on 1 December 2026 without logging in; prices are as displayed that day. Product URLs are `https://www.amazon.de/dp/<ASIN>`.

## What the robot needs

- **Form factor:** Sony NP-F550 / NP-F570 size (2S Li-ion, 7.2–7.4 V nominal, about 71 × 38 × 20.6 mm). The thicker NP-F750/770 and NP-F970 do not fit the battery bay.
- **Current:** 2–5 A while walking, 6–8 A peaks for about a second expected, up to about 12 A if every loaded leg servo stalls at once (15 servos straight on the battery; estimates, see [power.md](power.md) section 3). This is the weak point of NP-F packs: their protection board decides the limit, and almost no seller publishes it. The body board has a 5 A fuse per servo chain against short circuits, but nothing that limits the total.
- **Capacity:** at least 2000 mAh for 30 minutes.

## Recommendation

Buy the **Baxxtar Pro NP-F550 (B01MXJBWIB, €26.95)** with the **Patona slim USB-C charger (B07CJGH6T4, €12.95)**. It is the only well-reviewed pack whose listed size (71 × 38 × 20 mm, 91 g) matches the original bay, and it is cheap enough to bench-test: load it to 6–8 A and see whether the protection trips before building around it.

If it cuts out, the fallback is the SmallRig 4331, the only pack with a published high limit, but it is 23 mm thick, so the battery bay would need about 2.5 mm more depth.

## NP-F550-size packs

| Pack | ASIN | Price | Claimed capacity | Size, weight | USB-C charging | Discharge limit |
|---|---|---|---|---|---|---|
| Baxxtar Pro NP-F550 | B01MXJBWIB | €26.95 | 3500 mAh | 71 × 38 × 20 mm, 91 g | no | not published |
| Patona Protect NP-F550 | B08THTHYBW | €30.95 | 3500 mAh / 25.2 Wh | 71 × 39 × 21 mm, 106 g | no | not published |
| SmallRig 4331 NP-F550 | B0CHDVFTLX | €49.90 | 3500 mAh / 25.4 Wh | 71 × 38 × **23** mm, 133 g | yes | 12–18 A protection (third-party spec sheet) |
| Patona Platinum USB-C NP-F550 | B0FXMT7J9K | €33.95 | 3500 mAh / 25.2 Wh | 71 × 38 × **23** mm, 112 g | yes | not published |
| Neewer 2-pack + dual charger | B06XDC47YM | €45.49 | 2 × 2600 mAh | not listed | no | not published |

- Both USB-C packs are 23 mm thick against 20.6 mm for the original; SmallRig's own page says its USB-C pack is larger than a standard NP-F550.
- The SmallRig 12–18 A figure comes from a reseller's spec sheet, not the amazon.de page; its cut-off voltage is 5.0 V, below our 6.4 V floor, so the firmware low-voltage cut-off is still needed.
- 3500 mAh is at the top of what two 18650 cells deliver; expect somewhat less in practice.
- The only measurement found for this battery class is a hobby build log on an unbranded NP-F970: fine at 4.5 A, tripped above about 5 A. No measurement was found for any of the packs above, so the 6–8 A peaks are unverified for all but the SmallRig.

## Connection

The original design reaches the battery's two recessed contacts with 2.5 mm banana pins on a small PCB that sits on top of the battery support. That board is still needed: solder two leads from it to the battery pads (J1) of our body board. The pads are at the top edge of the body board, below the contact board, so the leads are a few centimetres long; the pads take 0.5 mm² wire.

Ready-made NP-F adapter plates exist (SmallRig 3018, B091TRMFYT, €34.90, 94 × 18.7 × 45.9 mm) but they are larger than the battery, end in barrel connectors that are marginal for 6–8 A, and none was found with bare wire leads.

## If NP-F packs cannot deliver the peaks

A hobby LiPo has no such limit but also no protection circuit.

- **Gens ace 2S 2200 mAh "Shorty", XT60 (B09NKR5TND, €16.14):** 73 × 33 × 18 mm, 106 g. It is 2 mm longer than the NP-F bay. The C-rating is not stated on the page.
- **Charger:** ISDT PD60 balance charger (B0B2RCS86H, €18.99), needs a USB-C PD supply.
- **Trade-off:** no over-current, short-circuit or under-voltage cut-off. It needs the firmware low-voltage cut-off at about 6.6–6.8 V, an inline fuse in the battery lead (the per-chain fuses on the body board do not cover a short on the board itself, and a LiPo short can exceed their 50 A breaking rating), balance charging off the robot and a LiPo-safe bag.

No 2S pack of 1500 mAh or more was found that fits inside the NP-F envelope.
