# Sources: classification exercises

Sources for `exercises/classification/`. HTS lines were read from the USITC REST API (current release: 2026 HTS Revision 23). CBP rulings were read from the CROSS single-ruling API; the CROSS search API (`/api/search`) returned HTTP 403 ("Security parameters are missing from this request context") on two attempts, so ruling numbers were located by web search and then fetched from CBP directly.

| fact | url | accessed |
|---|---|---|
| Current HTSUS edition is 2026 HTS Revision 23 | https://hts.usitc.gov/reststop/currentRelease | 2026-11-22 |
| P01: 9617.00.10.00 exists in the current HTSUS; general rate 7.2% | https://hts.usitc.gov/reststop/exportList?from=9617&to=9618&format=JSON&styles=false | 2026-11-22 |
| P02: 6109.10.00.12 exists in the current HTSUS; general rate 16.5% | https://hts.usitc.gov/reststop/exportList?from=6109&to=6110&format=JSON&styles=false | 2026-11-22 |
| P03: 4202.31.60.00 exists in the current HTSUS; general rate 8% | https://hts.usitc.gov/reststop/exportList?from=4202&to=4203&format=JSON&styles=false | 2026-11-22 |
| P04: 9405.21.60.10 exists in the current HTSUS; general rate 6% | https://hts.usitc.gov/reststop/exportList?from=9405&to=9406&format=JSON&styles=false | 2026-11-22 |
| P05: 8507.60.00.90 exists in the current HTSUS; general rate 3.4% | https://hts.usitc.gov/reststop/exportList?from=8507&to=8508&format=JSON&styles=false | 2026-11-22 |
| P06: 8518.30.20.00 exists in the current HTSUS; general rate Free | https://hts.usitc.gov/reststop/exportList?from=8518&to=8519&format=JSON&styles=false | 2026-11-22 |
| P07: 4202.92.31.20 exists in the current HTSUS; general rate 17.6% | https://hts.usitc.gov/reststop/exportList?from=4202&to=4203&format=JSON&styles=false | 2026-11-22 |
| P08: 6912.00.44.00 exists in the current HTSUS; general rate 10% | https://hts.usitc.gov/reststop/exportList?from=6912&to=6913&format=JSON&styles=false | 2026-11-22 |
| P09: 9401.69.60.11 exists in the current HTSUS; general rate Free | https://hts.usitc.gov/reststop/exportList?from=9401&to=9402&format=JSON&styles=false | 2026-11-22 |
| P10: 9503.00.00.73 exists in the current HTSUS; general rate Free | https://hts.usitc.gov/reststop/exportList?from=9503&to=9504&format=JSON&styles=false | 2026-11-22 |
| P11: 6404.11.90.20 exists in the current HTSUS; general rate 20% | https://hts.usitc.gov/reststop/exportList?from=6404&to=6405&format=JSON&styles=false | 2026-11-22 |
| P12: 4202.99.90.00 exists in the current HTSUS; general rate 20% | https://hts.usitc.gov/reststop/exportList?from=4202&to=4203&format=JSON&styles=false | 2026-11-22 |
| P13: 8516.79.00.00 exists in the current HTSUS; general rate 2.7% | https://hts.usitc.gov/reststop/exportList?from=8516&to=8517&format=JSON&styles=false | 2026-11-22 |
| P14: 7318.15.20.65 exists in the current HTSUS; general rate Free | https://hts.usitc.gov/reststop/exportList?from=7318&to=7319&format=JSON&styles=false | 2026-11-22 |
| P15: 8708.30.50.90 exists in the current HTSUS; general rate 2.5% | https://hts.usitc.gov/reststop/exportList?from=8708&to=8709&format=JSON&styles=false | 2026-11-22 |
| P16: 0901.21.00.20 exists in the current HTSUS; general rate Free | https://hts.usitc.gov/reststop/exportList?from=0901&to=0902&format=JSON&styles=false | 2026-11-22 |
| P17: 1509.20.20.90 exists in the current HTSUS; general rate 5¢/kg on contents and container | https://hts.usitc.gov/reststop/exportList?from=1509&to=1510&format=JSON&styles=false | 2026-11-22 |
| P18: 6912.00.44.00 exists in the current HTSUS; general rate 10% | https://hts.usitc.gov/reststop/exportList?from=6912&to=6913&format=JSON&styles=false | 2026-11-22 |
| P19: 8467.21.00.10 exists in the current HTSUS; general rate 1.7% | https://hts.usitc.gov/reststop/exportList?from=8467&to=8468&format=JSON&styles=false | 2026-11-22 |
| P20: 8541.43.00.10 exists in the current HTSUS; general rate Free | https://hts.usitc.gov/reststop/exportList?from=8541&to=8542&format=JSON&styles=false | 2026-11-22 |
| HQ H303684 (2021-07-07): Revocation of NY N297758, NY N297169, NY N254461 and NY N264760; classification of insulated stainless steel beverage containers; tariff 9617.00.10 (cited for P01) | https://rulings.cbp.gov/ruling/H303684 (JSON: https://rulings.cbp.gov/api/ruling/H303684) | 2026-11-22 |
| NY N356922 (2026-01-28): The tariff classification of a double-walled vacuum sealed stainless-steel tumbler from China; tariff 9617.00.1000 (cited for P01) | https://rulings.cbp.gov/ruling/N356922 (JSON: https://rulings.cbp.gov/api/ruling/N356922) | 2026-11-22 |
| NY N296889 (2018-05-29): The tariff classification of men’s T-shirts from China; tariff 6109.10.0012 (cited for P02) | https://rulings.cbp.gov/ruling/N296889 (JSON: https://rulings.cbp.gov/api/ruling/N296889) | 2026-11-22 |
| NY N263361 (2015-04-20): The tariff classification of a wallet from China; tariff 4202.31.6000 (cited for P03) | https://rulings.cbp.gov/ruling/N263361 (JSON: https://rulings.cbp.gov/api/ruling/N263361) | 2026-11-22 |
| NY N268415 (2015-09-25): The tariff classification of a wallet from China; tariff 4202.31.6000 (cited for P03) | https://rulings.cbp.gov/ruling/N268415 (JSON: https://rulings.cbp.gov/api/ruling/N268415) | 2026-11-22 |
| NY N308972 (2020-02-11): The tariff classification of desk lamps and floor-standing lamps from China; tariff 9405.20.6010, 9903.88.03 (cited for P04) | https://rulings.cbp.gov/ruling/N308972 (JSON: https://rulings.cbp.gov/api/ruling/N308972) | 2026-11-22 |
| NY N351893 (2025-08-22): The tariff classification and country of origin of a power bank; tariff 8507.60.0020, 9903.01.24, 9903.01.25, 9903.88.15 (cited for P05) | https://rulings.cbp.gov/ruling/N351893 (JSON: https://rulings.cbp.gov/api/ruling/N351893) | 2026-11-22 |
| NY N301461 (2018-11-20): The tariff classification of USB chargers, a USB power bank, a wireless Ethernet adapter, and a Bluetooth music receiver from China; tariff 8504.40.9510, 8507.60.0020, 8517.62.0090 (cited for P05) | https://rulings.cbp.gov/ruling/N301461 (JSON: https://rulings.cbp.gov/api/ruling/N301461) | 2026-11-22 |
| HQ H346387 (2025-09-08): Tariff classification of a wireless stereo headset with microphone and a USB dongle transceiver from China; mobile phone handsets, batteries, and wireless earphones imported together; wireless earbuds from China; revocation of HQ H251033 and NY N308565; modification of HQ H245902; tariff 8518.30.20 (cited for P06) | https://rulings.cbp.gov/ruling/H346387 (JSON: https://rulings.cbp.gov/api/ruling/H346387) | 2026-11-22 |
| HQ H317791 (2024-07-01): Tariff classification of Bluetooth enabled wireless headphone sets from China, Mexico and an undisclosed country of origin; Revocation of NY N012174 (June 12, 2007), NY N012171 (June 12, 2007), NY N022197 (February 19, 2008), NY N022195 (February 20, 2008), NY N022204 (February 20, 2008), NY N170023 (July 8, 2011), NY N220756 (June 28, 2012), NY N240329 (April 22, 2013), and NY N269695 (October 30, 2015); tariff 8518.30.20 (cited for P06) | https://rulings.cbp.gov/ruling/H317791 (JSON: https://rulings.cbp.gov/api/ruling/H317791) | 2026-11-22 |
| NY N326743 (2022-07-20): The tariff classification and country of origin for a backpack from Cambodia;  19 CFR 102.21 (c)(2); tariff shift; tariff 4202.92.3120 (cited for P07) | https://rulings.cbp.gov/ruling/N326743 (JSON: https://rulings.cbp.gov/api/ruling/N326743) | 2026-11-22 |
| NY N278845 (2016-09-29): The tariff classification of a backpack and garment bag from China; tariff 4202.92.3120, 4202.92.3131 (cited for P07) | https://rulings.cbp.gov/ruling/N278845 (JSON: https://rulings.cbp.gov/api/ruling/N278845) | 2026-11-22 |
| NY N262709 (2015-04-14): The tariff classification of a stoneware ceramic mug from China; tariff 6912.00.4400 (cited for P08) | https://rulings.cbp.gov/ruling/N262709 (JSON: https://rulings.cbp.gov/api/ruling/N262709) | 2026-11-22 |
| NY N299869 (2018-08-28): The tariff classification of cocoa mix from the United States and a mug from China; tariff 6912.00.4400, 9801.00.1098 (cited for P08) | https://rulings.cbp.gov/ruling/N299869 (JSON: https://rulings.cbp.gov/api/ruling/N299869) | 2026-11-22 |
| NY N308664 (2020-01-14): The tariff classification of a chair from China; tariff 9401.69.6011, 9903.88.04 (cited for P09) | https://rulings.cbp.gov/ruling/N308664 (JSON: https://rulings.cbp.gov/api/ruling/N308664) | 2026-11-22 |
| NY N350583 (2025-07-07): The tariff classification of a foam block set from China; tariff 9503.00.0073, 9903.01.24, 9903.01.25 (cited for P10) | https://rulings.cbp.gov/ruling/N350583 (JSON: https://rulings.cbp.gov/api/ruling/N350583) | 2026-11-22 |
| NY N318705 (2021-04-08): The tariff classification “Trebl creative construction bricks” from China; tariff 9503.00.0090 (cited for P10) | https://rulings.cbp.gov/ruling/N318705 (JSON: https://rulings.cbp.gov/api/ruling/N318705) | 2026-11-22 |
| NY N335098 (2023-09-27): The tariff classification of footwear from China; tariff 6404.11.9020, 9903.88.15 (cited for P11) | https://rulings.cbp.gov/ruling/N335098 (JSON: https://rulings.cbp.gov/api/ruling/N335098) | 2026-11-22 |
| NY N247003 (2013-12-20): The tariff classification of footwear from China; tariff 6404.11.9020 (cited for P11) | https://rulings.cbp.gov/ruling/N247003 (JSON: https://rulings.cbp.gov/api/ruling/N247003) | 2026-11-22 |
| NY N217256 (2012-06-04): The tariff classification of a cell phone case from China; tariff 4202.99.9000 (cited for P12) | https://rulings.cbp.gov/ruling/N217256 (JSON: https://rulings.cbp.gov/api/ruling/N217256) | 2026-11-22 |
| NY N296512 (2018-05-09): The tariff classification of cellphone cases from China; tariff 3926.90.9996, 4202.99.9000 (cited for P12) | https://rulings.cbp.gov/ruling/N296512 (JSON: https://rulings.cbp.gov/api/ruling/N296512) | 2026-11-22 |
| NY N306212 (2019-09-16): The tariff classification of an electric kettle from China; tariff 8516.79.0000 (cited for P13) | https://rulings.cbp.gov/ruling/N306212 (JSON: https://rulings.cbp.gov/api/ruling/N306212) | 2026-11-22 |
| NY N090529 (2010-01-15): The tariff classification of a flange bolt kit from China; tariff 7318.15.2065 (cited for P14) | https://rulings.cbp.gov/ruling/N090529 (JSON: https://rulings.cbp.gov/api/ruling/N090529) | 2026-11-22 |
| NY N302111 (2019-02-11): The tariff classification of a steel hex head bolt from Japan; tariff 7318.15.8066 (cited for P14) | https://rulings.cbp.gov/ruling/N302111 (JSON: https://rulings.cbp.gov/api/ruling/N302111) | 2026-11-22 |
| NY N345796 (2025-02-27): The tariff classification of disc brake pads from Cambodia; tariff 8708.30.5090 (cited for P15) | https://rulings.cbp.gov/ruling/N345796 (JSON: https://rulings.cbp.gov/api/ruling/N345796) | 2026-11-22 |
| NY N211680 (2012-04-19): The tariff classification of a metal backing plate from an unspecified country; tariff 8708.30.5090 (cited for P15) | https://rulings.cbp.gov/ruling/N211680 (JSON: https://rulings.cbp.gov/api/ruling/N211680) | 2026-11-22 |
| NY N306336 (2019-10-16): The tariff classification of coffee from Italy; tariff 0901.21.0035, 0901.21.0045, 0901.22.0035, 0901.22.0045 (cited for P16) | https://rulings.cbp.gov/ruling/N306336 (JSON: https://rulings.cbp.gov/api/ruling/N306336) | 2026-11-22 |
| NY N359022 (2026-03-17): The tariff classification of Extra Virgin Olive Oil from Greece; tariff 1509.20.2030 (cited for P17) | https://rulings.cbp.gov/ruling/N359022 (JSON: https://rulings.cbp.gov/api/ruling/N359022) | 2026-11-22 |
| NY N334248 (2023-07-28): The tariff classification of a ceramic cup and spoon from China; tariff 6912.00.4500, 9817.95.05 (cited for P18) | https://rulings.cbp.gov/ruling/N334248 (JSON: https://rulings.cbp.gov/api/ruling/N334248) | 2026-11-22 |
| NY N317503 (2021-03-02): The tariff classification of a Drill/Driver and a tool kit from China; tariff 8467.21.0010, 8467.29.0055, 9903.88.15 (cited for P19) | https://rulings.cbp.gov/ruling/N317503 (JSON: https://rulings.cbp.gov/api/ruling/N317503) | 2026-11-22 |
| NY N338270 (2024-02-29): The tariff classification and country of origin of solar panels; tariff 8541.43.0010 (cited for P20) | https://rulings.cbp.gov/ruling/N338270 (JSON: https://rulings.cbp.gov/api/ruling/N338270) | 2026-11-22 |
| NY N355286 (2025-11-19): The country of origin of solar panels; tariff 8541.43.0010, 9903.02.60, 9903.45.25 (cited for P20) | https://rulings.cbp.gov/ruling/N355286 (JSON: https://rulings.cbp.gov/api/ruling/N355286) | 2026-11-22 |
| Heading 6813 covers friction material for brakes, not mounted | https://hts.usitc.gov/reststop/exportList?from=6813&to=6814&format=JSON&styles=false | 2026-11-22 |
| Heading 8501 includes photovoltaic DC and AC generators | https://hts.usitc.gov/reststop/exportList?from=8501&to=8502&format=JSON&styles=false | 2026-11-22 |
| Heading 8215 covers spoons; alternative code for the P18 teaspoon | https://hts.usitc.gov/reststop/exportList?from=8215&to=8216&format=JSON&styles=false | 2026-11-22 |
| Alternative code for P12: 3926.90.99.89, general rate 5.3% | https://hts.usitc.gov/reststop/exportList?from=3926&to=3927&format=JSON&styles=false | 2026-11-22 |
| NY N308565 (2020) classified wireless earbuds in 8517.62.0090; revoked by HQ H346387 | https://rulings.cbp.gov/ruling/N308565 | 2026-11-22 |
| Explanatory Note to 9617 covers double-walled stainless vacuum flasks without an outer case (quoted in HQ H303684) | https://rulings.cbp.gov/ruling/H303684 | 2026-11-22 |
| Section XVI Note 3 principal-function test applied to wireless earphones (quoted in HQ H346387) | https://rulings.cbp.gov/ruling/H346387 | 2026-11-22 |
| Chapter 39 Note 2(y) excludes Chapter 95 toys from plastics (quoted in NY N318705) | https://rulings.cbp.gov/ruling/N318705 | 2026-11-22 |
| Chapter 85 Note 10 governs PV modules that cannot supply power directly to an external load (applied in NY N338270) | https://rulings.cbp.gov/ruling/N338270 | 2026-11-22 |
| Tariff definition of a mug (Ross Products v. United States) and GRI 3(b) for a cup and spoon set (quoted in NY N334248) | https://rulings.cbp.gov/ruling/N334248 | 2026-11-22 |
| Bolt versus screw distinction under ASME B18.2.1 (applied in NY N302111) | https://rulings.cbp.gov/ruling/N302111 | 2026-11-22 |
| Brake linings are for drum brakes, pads for disc brakes (NY N345796, citing N211680) | https://rulings.cbp.gov/ruling/N345796 | 2026-11-22 |
| Chapter 94 Explanatory Note definition of upholstered seats (quoted in NY N308664) | https://rulings.cbp.gov/ruling/N308664 | 2026-11-22 |

Web search (used only to find ruling numbers; every ruling cited above was then read from rulings.cbp.gov): queries on ruling databases mirroring CROSS, for example open-gov.usebase.io and customsmobile.com. No fact in the exercises rests on those mirrors.
