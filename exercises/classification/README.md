# Classification exercises: 20 everyday products to 10-digit HTSUS

**Training exercises, not binding rulings.** These classifications show method. Only a CBP ruling issued under 19 CFR Part 177 binds CBP, and only for the exact goods described in it. Product facts below are hypothetical.

**Result:** all 20 codes exist in the current HTSUS (2026 HTS Revision 23, checked through the USITC REST API on 2026-11-22), and every product has at least one CBP ruling fetched from CROSS that supports the heading. Five need caveats: P04, P05 and P16 rely on rulings that cite older statistical suffixes or a pre-2022 subheading; P18 relies on an analogous ruling; P12 is genuinely ambiguous (CBP has split similar goods between two headings).

Files:
- `classifications.csv`: one row per product (code, HTS description path, general rate, GRIs, CROSS ruling, verification flags).
- `verification_evidence.json`: the exact HTS rows (heading down to the 10-digit line) and CROSS metadata used for each check.

## How to classify: GRIs 1 to 6 in order

1. **GRI 1.** Classify by the terms of the 4-digit headings and any Section or Chapter notes. Section and chapter titles are for reference only. Most goods stop here.
2. **GRI 2.** (a) Incomplete, unfinished or unassembled goods take the heading of the finished article if they have its essential character. (b) A reference to a material includes mixtures and combinations with other materials.
3. **GRI 3.** When goods are prima facie classifiable in two or more headings: (a) the most specific description wins; (b) mixtures, composite goods and sets put up for retail sale go by the component that gives the essential character; (c) otherwise, the heading that occurs last in numerical order.
4. **GRI 4.** Goods that fit no heading go to the heading for the most akin goods.
5. **GRI 5.** Cases and packing: fitted cases presented with their article (5(a)) and ordinary packing (5(b)) classify with the goods.
6. **GRI 6.** Apply the same logic at subheading level, comparing only subheadings at the same level. US Additional Rules (for example, "principal use") then decide the 8-digit line, and statistical notes decide the 10-digit suffix.

The duty rate sits on the 8-digit line; statistical suffixes (digits 9 and 10) carry no rate of their own. The "general" (column 1) rate is the normal trade relations rate. It excludes Chapter 99 additional duties (Section 301, Section 232, Section 201, and the IEEPA duties at the center of this project).

## How to verify

**HTS (hts.usitc.gov).**
- Keyword search: `https://hts.usitc.gov/reststop/search?keyword=<term>` returns a JSON array of matching lines.
- Heading range: `https://hts.usitc.gov/reststop/exportList?from=<4-digit>&to=<next 4-digit>&format=JSON&styles=false` returns every line in the range in tariff order. Each element has `htsno`, `indent`, `description`, `general`, `special`, `other`, `units`, `footnotes`. Rows with an empty `htsno` are indented text headers; rebuild the description path by walking up to the nearest row with a lower `indent`.
- Current edition: `https://hts.usitc.gov/reststop/currentRelease`.

**CBP rulings (rulings.cbp.gov).** The CROSS search API (`/api/search`) refused automated requests ("Security parameters are missing") on two attempts. Ruling numbers were found by web search, then each was fetched from the single-ruling endpoint `https://rulings.cbp.gov/api/ruling/<number>`, which returns JSON with `rulingNumber`, `rulingDate`, `subject`, `tariffs`, `revokedBy`, `modifiedBy` and the full `text`. In the browser, use `https://rulings.cbp.gov/ruling/<number>`. Always check `revokedBy` and `modifiedBy`, and check that the cited 10-digit code still exists in the current HTS.

---

## P01. Stainless steel vacuum-insulated water bottle (750 ml)

**Facts:** double-walled stainless steel, vacuum between the walls, no protective outer case, 750 ml.
**Candidates:** 7323 (household articles of iron or steel), 9617 (vacuum flasks and other vacuum vessels).
**GRI 1:** 9617 names vacuum vessels, a more specific description of what the article does. CBP's HQ H303684 (2021) revoked four rulings that had used 7323 because the bottles lacked an outer case, citing the revised Explanatory Note that covers double-walled stainless vacuum flasks without an outer case.
**GRI 6:** capacity decides the subheading: not exceeding 1 liter.
**Code:** 9617.00.10.00. **General rate:** 7.2%.
**CROSS:** HQ H303684 (2021-07-07); NY N356922 (2026-01-28, vacuum tumbler, 9617.00.1000).
**Status:** HTS verified; CROSS verified.

## P02. Men's cotton knit T-shirt

**Facts:** 100% cotton jersey knit, crew neck, short hemmed sleeves, hemmed bottom, colored with a screen print.
**Candidates:** 6109 (T-shirts, knitted), 6110 (sweaters, pullovers), 6205 (woven shirts).
**GRI 1:** knit fabric sends it to Chapter 61, not 62. Heading 6109 names T-shirts, which is more specific than the sweaters and pullovers of 6110.
**GRI 6:** 6109.10 (of cotton), then statistical suffixes: .04 is limited to all-white T-shirts without pockets, trim or embroidery, so this colored, printed tee goes to "Other T-shirts: Men's".
**Code:** 6109.10.00.12. **General rate:** 16.5%.
**CROSS:** NY N296889 (2018-05-29). The importer proposed 6109.10.0027; CBP held 6109.10.0012 for a men's printed cotton tee.
**Status:** HTS verified; CROSS verified.

## P03. Leather wallet

**Facts:** bifold wallet, outer surface entirely of cowhide leather.
**Candidates:** 4202 (wallets named in the heading), 4205 (other articles of leather).
**GRI 1:** heading 4202 names wallets, so it beats the residual leather heading 4205.
**GRI 6:** 4202.31 covers articles normally carried in the pocket or handbag with an outer surface of leather. Within it, reptile leather (4202.31.30) versus other (4202.31.60).
**Code:** 4202.31.60.00. **General rate:** 8%.
**CROSS:** NY N263361 (2015-04-20) and NY N268415 (2015-09-25), both 4202.31.6000. N263361 is a useful extension: a wallet with equal leather and cotton surfaces went to the leather subheading under GRI 3(b) because the leather was worth more.
**Status:** HTS verified; CROSS verified.

## P04. LED desk lamp

**Facts:** aluminum arm and base, integrated LED module (no replaceable bulbs), household use.
**Candidates:** 9405 (luminaires), 8539 (lamps and LED light sources), 8543 (electrical apparatus not elsewhere specified).
**GRI 1:** the article is a complete luminaire, not a light source, so 9405.
**GRI 6:** since HS 2022, desk luminaires split by "designed for use solely with LED light sources" (9405.21) versus other (9405.29). Then base metal (aluminum), not brass, so "Other" (9405.21.60), then household.
**Code:** 9405.21.60.10. **General rate:** 6%.
**CROSS:** NY N308972 (2020-02-11) classified steel desk lamps in 9405.20.6010. That subheading no longer exists; the ruling supports the heading and the base-metal and household logic only.
**Status:** HTS verified; CROSS verified at heading level (precedent predates the 2022 subheading split).

## P05. Lithium-ion power bank

**Facts:** 10,000 mAh lithium-ion pack with USB-C input and output, used to recharge phones.
**Candidates:** 8507 (electric storage batteries), 8504 (static converters, for the charging circuitry).
**GRI 1:** the article's purpose is to store and supply electricity. CBP treats the conversion circuitry as ancillary to that function (N351893).
**GRI 6:** 8507.60 (lithium-ion). The current HTS splits the 10-digit level into .10 (EV traction batteries), .30 (encased battery energy storage systems) and .90 (other). A consumer power bank is "Other".
**Code:** 8507.60.00.90. **General rate:** 3.4%.
**CROSS:** NY N351893 (2025-08-22) and NY N301461 (2018-11-20) both cite 8507.60.0020, a suffix that is not in the current HTS. N351893 also lists IEEPA lines 9903.01.24 and 9903.01.25 for China origin, a direct link to this project's refund use case.
**Status:** HTS verified; CROSS verified at 8-digit level (suffix since restructured).

## P06. Wireless Bluetooth earbuds

**Facts:** true wireless earbuds with microphones, sold in retail packaging with a charging case and USB-C cable.
**Candidates:** 8517.62 (apparatus for transmission or reception of data), 8518.30 (headphones and earphones, whether or not combined with a microphone).
**GRI 1 and Section XVI Note 3:** a composite machine is classified by its principal function. CBP now holds that converting signals to sound is principal; Bluetooth is secondary.
**GRI 3(b):** the earbuds give the retail set its essential character over the case and cable.
**GRI 6:** 8518.30.20 (other than line telephone handsets).
**Code:** 8518.30.20.00. **General rate:** Free.
**CROSS:** HQ H346387 (2025-09-08) revoked NY N308565, which had put wireless earbuds in 8517.62.0090. HQ H317791 (2024-07-01) did the same for Bluetooth headsets.
**Status:** HTS verified; CROSS verified.

## P07. Laptop backpack, textile outer surface

**Facts:** backpack, outer surface 100% polyester woven fabric, padded laptop sleeve inside.
**Candidates:** 4202.12 (briefcases, computer cases), 4202.92 (travel, sports and similar bags, which include backpacks).
**GRI 1:** heading 4202 names "knapsacks and backpacks". A laptop sleeve inside does not turn a backpack into a briefcase-type computer case.
**GRI 6:** 4202.92 (outer surface of textile), travel, sports and similar bags, man-made fibers (4202.92.31), then the backpack suffix.
**Code:** 4202.92.31.20. **General rate:** 17.6%.
**CROSS:** NY N326743 (2022-07-20, polyester backpack, 4202.92.3120); NY N278845 (2016-09-29, polyester backpack with padded laptop pocket, 4202.92.3120).
**Status:** HTS verified; CROSS verified.

## P08. Ceramic coffee mug

**Facts:** stoneware, 12 oz, straight sided, flat bottom, C-shaped handle, not sold with a saucer or in a specified set.
**Candidates:** 6911 (porcelain or china tableware), 6912 (other ceramic tableware).
**GRI 1:** stoneware is not porcelain or china, so 6912.
**GRI 6:** household tableware, not hotel ware, not in a specified set, then the eo nomine line for mugs. A "mug" has a tariff meaning (Ross Products v. United States): straight or barrel sided, about the same width top and bottom, heavier handle, not used with a saucer. A handled cup that fails this test goes to 6912.00.45.
**Code:** 6912.00.44.00. **General rate:** 10%.
**CROSS:** NY N262709 (2015-04-14, 12 oz stoneware mug); NY N299869 (2018-08-28).
**Status:** HTS verified; CROSS verified.

## P09. Wooden dining chair

**Facts:** hardwood frame (not teak), solid wooden seat, no upholstery, household use.
**Candidates:** 9401 (seats), 4421 (other articles of wood).
**GRI 1:** Chapter 94 covers seats; 9401 is specific, so it beats the residual wood heading.
**GRI 6:** "Other seats, with wooden frames", then upholstered (9401.61) versus other (9401.69). Not bentwood, a chair, not teak, so 9401.69.60, then "Other household".
**Code:** 9401.69.60.11. **General rate:** Free.
**CROSS:** NY N308664 (2020-01-14). The importer proposed 9401.61 (upholstered); CBP used the Chapter 94 Explanatory Notes definition of upholstery and held a woven-strap seat is not upholstered. The ruling also lists Section 301 line 9903.88.04 for China origin.
**Status:** HTS verified; CROSS verified.

## P10. Plastic construction toy (interlocking bricks)

**Facts:** ABS plastic interlocking bricks in a retail box labeled for ages 6 to 12.
**Candidates:** 3926 (other articles of plastics), 9503 (other toys).
**GRI 1 and Chapter 39 Note 2(y):** Chapter 39 excludes articles of Chapter 95 (toys), so 9503.
**GRI 6:** 9503.00.00 has one rate line. The statistical suffix depends on whether the item is a "children's product" (15 U.S.C. 2052) and the labeled age range: 3 to 12 years gives .73.
**Code:** 9503.00.00.73. **General rate:** Free.
**CROSS:** NY N350583 (2025-07-07, foam building block set for ages 3+, 9503.00.0073; also lists IEEPA lines 9903.01.24 and 9903.01.25). NY N318705 (2021-04-08) rejected 3926 for construction bricks imported in bulk and repackaged after importation, and used 9503.00.0090 (no children's-product age labeling at entry).
**Status:** HTS verified; CROSS verified.

## P11. Men's running shoes

**Facts:** textile mesh upper, rubber/plastic outsole, athletic construction, valued over $12 per pair.
**Candidates:** 6402 (rubber/plastic uppers and soles), 6404 (textile uppers, rubber/plastic soles).
**GRI 1:** Chapter 64 notes classify the upper by the material with the greatest external surface area and the sole by the material with the greatest area in contact with the ground. Textile upper and rubber/plastic sole give 6404.
**GRI 6:** 6404.11 (sports and training footwear). The upper is not over 50% leather by external surface area (6404.11.20), so value bands decide: over $12/pair (6404.11.90), then "For men: Other".
**Code:** 6404.11.90.20. **General rate:** 20%.
**CROSS:** NY N335098 (2023-09-27, men's running shoe, woven TPU mesh upper, 6404.11.9020); NY N247003 (2013-12-20).
**Status:** HTS verified; CROSS verified.

## P12. Smartphone protective case (plastic)

**Facts:** molded polycarbonate shell, specially shaped and fitted to one phone model, no card pocket, no flap.
**Candidates:** 4202 ("similar containers" to the named cases), 3926 (other articles of plastics).
**GRI 1:** 4202 lists named cases (camera cases, spectacle cases) and "similar containers". By ejusdem generis, a fitted case that organizes, stores, protects and carries the phone shares those traits. 3926 is residual.
**GRI 6:** 4202.99 (other outer surface), then "Other" (4202.99.90).
**Code:** 4202.99.90.00. **General rate:** 20%.
**CROSS:** NY N217256 (2012-06-04, fitted cell phone case, 4202.99.9000). NY N296512 (2018-05-09) split three cases: the fitted molded case went to 4202.99.9000, two leather-look wrapped covers to 3926.90.9996 (now 3926.90.99.89, 5.3%).
**Status:** HTS verified; CROSS verified, but CBP practice is inconsistent. Confidence medium; get a binding ruling before filing at volume.

## P13. Electric kettle

**Facts:** 1.7 liter stainless steel kettle on a powered base, boils water only, household.
**Candidates:** 8516.10 (instantaneous or storage water heaters, immersion heaters), 8516.71 (coffee or tea makers), 8516.79 (other electrothermic appliances).
**GRI 1:** heading 8516 covers electrothermic domestic appliances.
**GRI 6:** a kettle heats water but does not brew, so not 8516.71. It is not a storage or instantaneous water heater of the 8516.10 kind. That leaves the residual 8516.79.
**Code:** 8516.79.00.00. **General rate:** 2.7%.
**CROSS:** NY N306212 (2019-09-16, stainless steel digital kettle with base, 8516.79.0000).
**Status:** HTS verified; CROSS verified.

## P14. Steel bolts with nuts

**Facts:** carbon steel hex head bolts, 10 mm thread diameter, designed to be used with a nut, shipped with matching hex nuts.
**Candidates:** 7318.15 (other screws and bolts, whether or not with nuts), 7318.16 (nuts).
**GRI 1:** heading 7318 covers threaded fasteners of iron or steel.
**GRI 6:** 7318.15 "whether or not with their nuts" covers the bolt and nut together. At 8 digits, a bolt (held stationary while the nut turns) entered with its nuts goes to 7318.15.20; then diameter 6 mm or more, hexagonal head, not stainless.
**Code:** 7318.15.20.65. **General rate:** Free.
**CROSS:** NY N090529 (2010-01-15, steel hex bolts over 6 mm with hex nuts, 7318.15.2065). Contrast NY N302111 (2019): a fastener that can be turned during assembly is a screw under ASME B18.2.1, giving 7318.15.8066 at 8.5%.
**Status:** HTS verified; CROSS verified.

## P15. Automotive brake pads

**Facts:** disc brake pads for passenger cars, friction material bonded to a steel backing plate, with shims.
**Candidates:** 6813 (friction material, unmounted), 8708.30 (brakes and parts for motor vehicles).
**GRI 1:** mounted on a backing plate and designed for a vehicle disc brake, the pad is a part of a motor vehicle brake, so 8708.
**GRI 6:** 8708.30.50 (for vehicles other than agricultural tractors). The suffix .40 "mounted brake linings" covers drum brake linings, not disc pads, so "Other".
**Code:** 8708.30.50.90. **General rate:** 2.5%.
**CROSS:** NY N345796 (2025-02-27) rejected the importer's proposed 8708.30.5040 for disc pads and held 8708.30.5090; NY N211680 (2012-04-19) gives the same drum-versus-disc reasoning.
**Status:** HTS verified; CROSS verified.

## P16. Roasted coffee beans

**Facts:** whole roasted arabica beans, not decaffeinated, not certified organic, 340 g retail bag.
**Candidates:** 0901 (coffee, roasted or not), 2101 (extracts and preparations of coffee).
**GRI 1:** whole roasted beans are coffee of 0901, not an extract or preparation.
**GRI 6:** roasted (0901.2), not decaffeinated (0901.21.00, one rate line). Suffixes split retail containers of 2 kg or less by arabica, robusta and other, then organic versus other.
**Code:** 0901.21.00.20. **General rate:** Free.
**CROSS:** NY N306336 (2019-10-16) classified non-organic roasted coffee in retail pods as 0901.21.0045, a suffix that has since been replaced by the arabica/robusta split. The ruling supports the 8-digit line.
**Status:** HTS verified; CROSS verified at 8-digit level (suffix since restructured).

## P17. Extra virgin olive oil

**Facts:** extra virgin olive oil, 500 ml glass bottle (well under 18 kg gross), not certified organic.
**Candidates:** 1509 (olive oil), 1510 (other oils obtained solely from olives).
**GRI 1:** oil pressed from olives and not chemically modified is 1509.
**GRI 6:** since HS 2022, 1509.20 is extra virgin. Immediate container under 18 kg goes to 1509.20.20, then organic (.30) versus other (.90).
**Code:** 1509.20.20.90. **General rate:** 5 cents/kg on contents and container (a specific duty, so gross weight including the glass drives the duty).
**CROSS:** NY N359022 (2026-03-17, extra virgin olive oil in a 750 ml tin, certified organic, 1509.20.2030). Same 8-digit line; the suffix differs only on organic status.
**Status:** HTS verified; CROSS verified.

## P18. Gift set: mug and teaspoon (GRI 3(b))

**Facts:** stoneware mug (P08 specification, $4.00) and stainless steel teaspoon ($0.60), packed together for retail sale for serving a hot drink.
**Candidates:** 6912 (ceramic tableware) for the mug, 8215 (spoons) for the teaspoon.
**GRI 1 and 3(a):** each heading describes only part of the set, so they are treated as equally specific.
**GRI 3(b):** a set put up for retail sale, for one activity, without repacking. The mug gives the essential character (bulk, value, role).
**GRI 6:** as P08.
**Code:** 6912.00.44.00. **General rate:** 10%.
**CROSS:** NY N334248 (2023-07-28) is analogous: a ceramic cup and spoon set, cup imparting essential character under GRI 3(b). There the cup failed the mug definition (6912.00.4500) and a Christmas motif added 9817.95.05. Our plain mug passes it.
**Status:** HTS verified; CROSS verified as analogous ruling only.

## P19. Cordless drill kit

**Facts:** 20V lithium-ion drill/driver with battery and charger, packaged for retail.
**Candidates:** 8467 (hand tools with self-contained motor), 8507 (battery), 8504 (charger).
**GRI 1 and 3(a):** each heading covers only part of the kit, so they are equally specific.
**GRI 3(b):** the kit is a retail set for one activity (drilling and driving). The drill gives the essential character.
**GRI 6:** 8467.21 (drills of all kinds), rotary, battery powered.
**Code:** 8467.21.00.10. **General rate:** 1.7%.
**CROSS:** NY N317503 (2021-03-02), Black & Decker 20V MAX lithium drill/driver with battery and charger, classified as a set under GRI 3(b) in 8467.21.0010.
**Status:** HTS verified; CROSS verified.

## P20. Solar panels

**Facts:** crystalline silicon photovoltaic module, about 400 W, no inverter, optimizer or other element that supplies power directly to an external load.
**Candidates:** 8541 (photovoltaic cells assembled in modules or made up into panels), 8501 (generators, which includes photovoltaic generators).
**GRI 1 and Chapter 85 Note 10:** a module that cannot supply power directly to an external load stays in 8541. Adding power electronics can move it to 8501.
**GRI 6:** 8541.43 (PV cells assembled in modules or panels), then the crystalline silicon suffix.
**Code:** 8541.43.00.10. **General rate:** Free.
**CROSS:** NY N338270 (2024-02-29, crystalline silicon panels of 400 to 560 W, 8541.43.0010, citing Note 10). NY N355286 (2025-11-19) adds Chapter 99 lines 9903.02.60 and 9903.45.25.
**Status:** HTS verified; CROSS verified.
