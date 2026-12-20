# Community build rankings reviewed for M3-4

Pick a hero and browse the best community builds. No enemy roster or buy plan is needed.
`build_ranking.rank_builds` returned every table below from normal games on
December 5 to 18, 2026 UTC. See [how it works in code](ARCHITECTURE.md#community-build-ranking-m3-4).

**A build's win rate partly reflects who plays it. It does not show that the build causes wins.
The record may include games played on earlier versions of the build.**
Every ranking returns this caveat for the panel to show.

## The formula in plain words

1. Find the hero's average win rate across players using a community build.
2. Take how far a build's win rate sits above or below that average.
3. Shrink the gap as if 200 average players had also used the build. A tiny
   record shrinks almost to zero and a popular one barely moves.
4. Subtract a margin for luck (two standard errors). The margin falls as more
   people use the build. What remains is the score.

A score of +2.1 means the build wins at least 2.1 points more than the average,
after allowing for luck. A score above zero is marked **proven**. Popularity
counts through steps 3 and 4: more players means more certainty, with no separate bonus.

In symbols, with `n` players and hero average `p`:
`(win rate - p) × n / (n + 200) - 2 × sqrt(p × (1 - p) / (n + 200))`.

**Why players and not games?** Counting games put a Vindicta build first on
162 games at 75.9%. Only 14 people had played it. Their results say more about
them than about the build. Counting people drops it to 68th.

## How we chose the numbers

We scored builds on December 1 to 9 and checked them against December 10 to 18.
Of nine values from 50 to 4,000, 200 players predicted the second period best
across the 17,752 builds with at least 20 games in both periods. We then repeated
the test on November 6 to 14 and 15 to 23, which played no part in the choice.
200 was best of the nine there too, across 14,061 builds.

The exact number matters little. Anything from about 100 to 500 performs almost
the same: in both tests the error stays within 1.4% of the best. A separate
October check favored 300, with 200 within 0.5% of it.

| Top five per hero, 44 heroes | December | November check | Across the November 26 patch |
|---|---:|---:|---:|
| Picks still in the next top five | 3.7 of 5 | 3.7 of 5 | 3.0 of 5 |
| Top pick still in the next top five | 43 | 43 | 35 |
| Same top pick | 25 | 24 | 19 |
| Picks above the hero's average next period | 94% | 92% | 88% |
| Average lead next period | 1.9 points | 1.9 points | 1.6 points |

The last two rows cover picks with at least 20 games in the next period.
This table excludes the copy rule. With copies folded the December overlap is
3.73 of 5. Every hero keeps at least two. Seven, Silver and Yamato keep exactly
two. A build can hold its place because the same strong players keep using it,
so stability is not evidence of cause.

## What "proven" means

Proven describes the record in this period. The list picks the best of at least 250
builds per hero, so some could pass by luck. We labeled builds in one period and
checked whether they beat the hero's average in the next.

| Periods | Proven builds | At or below average next | Clearly below next |
|---|---:|---:|---:|
| December 1 to 9, then 10 to 18 | 178 | 1 (0.6%) | 0 |
| November 6 to 14, then 15 to 23 | 171 | 4 (2.3%) | 0 |
| November 15 to 23, then December 10 to 18, across the patch | 177 | 17 (9.6%) | 5 |

Within one patch that is 5 of 349, or 1.4%. All five scored below half a point.
Had every build been exactly average, we would expect about 28 labels per period
from luck alone, so most labels reflect a lasting difference. That difference
includes the players, since many of the same people appear in both periods.

The score itself is less certain. Within one patch 7% of proven builds later led by
less than their score, and across the patch 28% did. The text therefore calls it a
cautious lead and never a guaranteed minimum.

## Enemy fit notes

With a roster, each build gets a note per need. It names the enemies and the items
that answer them, for example: "Crowd control from Wraith, Apollo: Unstoppable,
Debuff Reducer (Wraith only)." Where nothing is known to work, it says "No confirmed
answer" and lists what it looked for. That is not proof that the build has no answer.

Items found only in sections the author marked optional are labeled, for example
"Unstoppable (optional)". This matters: against all 43 other heroes, 217 of the 220
listed builds hold a crowd control answer, but only 125 have one outside their
optional sections. Fury Trance never counts, because it silences the buyer.

Debuff resistance shortens Paradox's silence, which needs an upgrade, but not the swap.
An item that relies on it therefore reads "Debuff Reducer (Paradox after an upgrade)",
matching the buy plan. Unstoppable and the barriers work on the swap from the start.

Counterspell, Ethereal Shift and manual cleanses, for example, are not credited
against crowd control.

| Need | What counts |
|---|---|
| Healing | Healing reduction |
| Bullet damage | 15% bullet resist, bullet immunity, disarm, or a cut to fire rate or all damage |
| Spirit damage | 15% spirit resist, or a cut to heavy spirit hits, spirit power, spirit damage or all damage |
| Melee damage | 15% melee resist or a cut to all damage |
| High health | Health-based damage, ignoring or stealing resistance, or cutting it by 8% at full stacks |
| Flight | A longer stun in the air or a pull to the ground |
| Stealth | A reveal |
| Mobility | A movement slow |
| Crowd control | Immunity, 20% debuff resist, Reactive Barrier or Indomitable, checked per enemy |

Heroes reviewed as Mixed create both a bullet and a spirit need. Street Brawl
items (tier 5) never count.

## Top fives

"Old" means the build was last updated before the November 26 patch. Its record
still comes from games after that patch. The judgments come from the item paths,
ability orders and records. An experienced player has not reviewed them yet.

The game counts, averages and shares below use the original December 19
snapshot and include only builds with at least 20 games. Later queries for
the same dates can include additional matches.

### Lash (popular, 894,487 games)

Average 52.5%. Kept 4 of 5 between periods. Sensible. The spirit slam build holds almost a quarter of all games and the gun build is a real alternative. Build 1051585 is a gun variant with few players and shows as unproven.

| Build ID | Name | Games | Players | Win rate | Share | Score | Maxed first | Updated |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 515322 | AShires' E6 Spirit Slam Lash | 212,215 | 51,821 | 54.8% | 23.7% | +1.8 | Ground Strike | Dec 11 |
| 894515 | ttv lordnm gun | 59,887 | 21,904 | 54.8% | 6.7% | +1.6 | Flog | Dec 12 |
| 335499 | twitch.tv/oses | 36,075 | 14,316 | 53.3% | 4.0% | -0.0 | Flog | Dec 15 |
| 1051585 | gun lash | 1,659 | 688 | 55.6% | 0.2% | -1.0 | Flog | Dec 7 |
| 923540 | LASH SKY SLAM \[55% WR\] \[deadlocklabs.gg\] | 59,469 | 17,561 | 52.2% | 6.6% | -1.0 | Ground Strike | Dec 19 |

### Haze (popular, 977,530 games)

Average 55.1%. Kept 5 of 5 between periods. Sensible. Gun carries lead, with one Fixation-first build. The three older builds still win after the patch and carry the date flag. The long-popular Parzelion build ranks seventh at 55.5%, level with the average once luck is allowed for.

| Build ID | Name | Games | Players | Win rate | Share | Score | Maxed first | Updated |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 951864 | 420 JAMSIDE MLG BLAZE IT DOUBLE QUICKSCOPE ANNIHIL | 96,293 | 30,960 | 57.7% | 9.9% | +2.1 | Sleep Dagger | Nov 5, old |
| 407725 | DEMBEK's M1 AIM GUN BUILD | 24,229 | 7,622 | 57.7% | 2.5% | +1.4 | Sleep Dagger | Nov 19, old |
| 923533 | HAZE RICOCHET CARRY \[58% WR\] \[deadlocklabs.gg\] | 48,630 | 15,276 | 57.0% | 5.0% | +1.1 | Sleep Dagger | Dec 19 |
| 262104 | SN\|P3R : Dance of Death | 100,743 | 31,715 | 56.7% | 10.3% | +1.1 | Fixation | Dec 3 |
| 932220 | DNLP Jamside | 18,680 | 6,916 | 57.4% | 1.9% | +1.1 | Sleep Dagger | Oct 25, old |

### Graves (popular and high win rate)

Average 57.6%. Kept 4 of 5 between periods. Sensible but narrow. Three are Jamlex builds with distinct tank or spirit paths. The fifth is a translated, older tank path that maxes another ability first, so it isn't folded.

| Build ID | Name | Games | Players | Win rate | Share | Score | Maxed first | Updated |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 987837 | Jamlex 350 Spirit Graves | 43,095 | 16,518 | 60.9% | 4.7% | +2.5 | Jar of Dead | Dec 6 |
| 872212 | Jamlex Tank Graves | 190,301 | 52,744 | 60.3% | 20.9% | +2.3 | Jar of Dead | Dec 13 |
| 567619 | YT Farmingbip Eternus Spirit Build Annotated | 34,867 | 13,080 | 59.6% | 3.8% | +1.1 | Jar of Dead | Dec 19 |
| 908388 | Jamlex Tank Graves but Tankier | 73,704 | 25,774 | 59.0% | 8.1% | +0.8 | Jar of Dead | Dec 13 |
| 959058 | Jamlex traduzido BR | 4,178 | 1,494 | 61.1% | 0.5% | +0.6 | Grasping Hands | Nov 4, old |

### Vindicta (popular)

Average 49.2%. Kept 3 of 5 between periods. Sensible. Flight-first carries rank above the most played Stake build, which is also proven.

| Build ID | Name | Games | Players | Win rate | Share | Score | Maxed first | Updated |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 120394 | turbo absolute vindicta 95% WR top 10 EU RU NA | 18,348 | 6,683 | 51.6% | 2.9% | +1.1 | Flight | Dec 14 |
| 609254 | #1 VINDICTA JAW 101% wr carry build (UPDATED) | 7,490 | 2,422 | 52.3% | 1.2% | +0.9 | Flight | Dec 18 |
| 554386 | Cashcoryy Rank #1 Vindicta Build | 164,374 | 51,379 | 50.5% | 25.9% | +0.9 | Stake | Dec 20 |
| 876266 | 改自 951 vin (Carry) | 2,217 | 999 | 53.6% | 0.3% | +0.8 | Flight | Oct 13, old |
| 608133 | ju vindicta | 37,293 | 13,093 | 50.4% | 5.9% | +0.4 | Flight | Nov 9, old |

### Mirage (less popular, low win rate)

Average 44.8%. Kept 5 of 5 between periods. Plausible. All five are Djinn's Mark builds with gun or spirit items. The bottom three are within luck of the average.

| Build ID | Name | Games | Players | Win rate | Share | Score | Maxed first | Updated |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 492664 | twitch.tv/oses | 28,392 | 12,935 | 46.6% | 9.9% | +0.9 | Djinn's Mark | Dec 19 |
| 632506 | GUN/CURSE Mirage \[Lockbuilds.com\] | 20,932 | 8,180 | 46.2% | 7.3% | +0.3 | Djinn's Mark | Dec 19 |
| 959463 | mirage | 23,157 | 10,802 | 45.7% | 8.1% | -0.1 | Djinn's Mark | Nov 4, old |
| 513534 | ttvcrayon\_fps spirit mirage | 47,321 | 19,709 | 45.3% | 16.5% | -0.3 | Djinn's Mark | Nov 20, old |
| 401649 | SN\|P3R: Djinn’s Devastation v2 | 32,475 | 13,315 | 45.2% | 11.3% | -0.5 | Djinn's Mark | Dec 3 |

### Kelvin (unpopular)

Average 49.9%. Kept 4 of 5 between periods. Sensible. A beam carry leads the grenade builds by a clear margin. The original it was edited from wins 53.6% but has only 541 players, so it ranks seventh.

| Build ID | Name | Games | Players | Win rate | Share | Score | Maxed first | Updated |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 986185 | kelvin tyy edit | 16,056 | 6,882 | 54.4% | 8.0% | +3.2 | Arctic Beam | Nov 13, old |
| 722326 | THE CARRY MACHINE - deadlocked.gg | 16,462 | 7,046 | 51.5% | 8.2% | +0.4 | Frost Grenade | Dec 19 |
| 648201 | best new update kelvin build (Oracle+) UPDATED | 14,816 | 6,861 | 51.0% | 7.4% | -0.1 | Frost Grenade | Nov 15, old |
| 844685 | TOP #1 KELVIN  // DAMAGE | 7,241 | 3,075 | 51.4% | 3.6% | -0.3 | Frost Grenade | Nov 26 |
| 229306 | Cirno's Healnade | 15,634 | 5,850 | 50.6% | 7.8% | -0.6 | Frost Grenade | Dec 18 |

### Baba (least played, changed on November 26 and 27)

Average 54.6%. Kept 4 of 5 between periods. Sensible. The leader's 63.4% held in both periods. Check it first when the next balance patch lands.

| Build ID | Name | Games | Players | Win rate | Share | Score | Maxed first | Updated |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 930889 | lomein build | 18,894 | 6,819 | 63.4% | 11.7% | +7.3 | Threadsap | Nov 16, old |
| 855720 | GILF BABA STEPS ALL OVER THE OPPONENTS | 11,523 | 4,404 | 59.9% | 7.1% | +3.5 | Threadsap | Nov 24, old |
| 855373 | Eido's Baba \[Lockbuilds.com\] | 10,052 | 3,985 | 59.5% | 6.2% | +3.1 | Threadsap | Dec 19 |
| 937785 | 2bStron9er ~ BABA 60% WR ~ \[PRO\] ~ \[ENG\] \[RU\] | 2,266 | 839 | 60.2% | 1.4% | +1.4 | Threadsap | Nov 26, old |
| 1036918 | \[EggMan Baba【Ult】85%↑ Winrate\]的副本 | 2,059 | 757 | 60.2% | 1.3% | +1.2 | Threadsap | Dec 2 |

### Nurse Harrow (released October 20)

Average 51.4%. Kept 4 of 5 between periods. Sensible. It separates leech carry builds from needle support builds. Carry wins more, which may partly reflect who picks it.

| Build ID | Name | Games | Players | Win rate | Share | Score | Maxed first | Updated |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 980060 | carry v2 \| most dmg every game. guaranteed. | 48,106 | 13,594 | 56.2% | 11.1% | +3.9 | Leech Therapy | Dec 10 |
| 959491 | spirit carry \| put the leeches in the bag bro. | 28,517 | 10,752 | 56.3% | 6.6% | +3.9 | Leech Therapy | Nov 22, old |
| 918450 | Piggy's Support Harrow (twitch.tv/piggyxdd) | 61,823 | 20,938 | 52.3% | 14.2% | +0.3 | Healing Needles | Dec 13 |
| 918190 | Saiah Harrow | 19,392 | 8,055 | 52.7% | 4.5% | +0.3 | Leech Therapy | Nov 24, old |
| 922005 | 951 support nurse | 1,206 | 506 | 55.0% | 0.3% | -1.2 | Healing Needles | Dec 3 |

### Violet (released October 16)

Average 49.3%. Kept 4 of 5 between periods. Sensible. Five Living Ink spirit builds. The item lists overlap by less than 80%, so variety is limited by what players use.

| Build ID | Name | Games | Players | Win rate | Share | Score | Maxed first | Updated |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 917816 | SunnyDriveViolet | 28,177 | 11,579 | 52.1% | 6.5% | +1.9 | Living Ink | Dec 4 |
| 880597 | NA #1 ARTIST - SHMUCK | 40,490 | 14,169 | 51.8% | 9.4% | +1.7 | Living Ink | Dec 8 |
| 894210 | Scribblenauts Gameplay!!! | 28,396 | 10,379 | 51.2% | 6.6% | +0.9 | Living Ink | Dec 16 |
| 898509 | MAX SPIRIT & BURN VIOLET - deadlocked.gg | 24,586 | 8,708 | 50.6% | 5.7% | +0.2 | Living Ink | Dec 19 |
| 904674 | data \| Insane Witch RDD | 6,760 | 1,984 | 51.8% | 1.6% | +0.2 | Living Ink | Dec 8 |

### Silver (changed on November 26)

Average 47.8%. Kept 2 of 5 between periods. Mixed. Two builds are proven. The other three are near the average and swap places, so only two of five picks carried over.

| Build ID | Name | Games | Players | Win rate | Share | Score | Maxed first | Updated |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 799982 | Grrrr bark bark awoooo! :3 | 57,226 | 18,300 | 49.4% | 8.0% | +0.8 | Boot Kick | Dec 9 |
| 1013039 | eido updated silver 12/11 | 9,161 | 2,660 | 49.9% | 1.3% | +0.1 | Lycan Curse | Dec 12 |
| 925323 | Tangerine Silver | 33,299 | 11,695 | 48.7% | 4.6% | -0.1 | Lycan Curse | Dec 19 |
| 622924 | ttv/ShiroRz major patch silver (new) | 42,972 | 14,440 | 48.5% | 6.0% | -0.1 | Lycan Curse | Dec 8 |
| 789921 | hoot silver | 37,760 | 14,958 | 48.4% | 5.3% | -0.2 | Lycan Curse | Dec 6 |

## Ability orders

71 of the 220 listed builds carry extra steps after a full order. Most start over:
Lash 515322 listed 32 steps and unlocked every ability twice. Some add other heroes'
abilities, such as Powder Keg at the end of Nurse Harrow 922005. The ranking skips
abilities outside the hero's kit and stops at the first second unlock or fourth
upgrade. Deadman Danny 892135 starts over without unlocking anything again, so
checking unlocks alone would miss it. Every build then shows 13 to 16 steps. No
rank, copy or "maxed first" ability changed.

We compared all 71 with the most common opening nine ability picks in six hours of
games on December 17. The first run's upgrade order matched every time, and its
unlock order matched 69 times. In Paradox 651526 and Billy 358231, players unlock
two abilities in a different order than listed.

## Copies, old builds and missing items

Two builds are copies when they share at least 80% of their items and max the
same ability first. The higher-scored one is shown and lists the other's Build ID.
In this sample that folds a Seven translation and a Mina copy. Cirno's Healnade
and Medi-Beam builds for Kelvin share 82% of their items but max different
abilities, so both can appear.

50 of the 220 listed builds predate the major patch. None contains an item missing
from the shop. In a sample of 5,000 Haze builds, most of those last updated before
May 2025 do contain one. Such items stay in the path marked unavailable.

## Heroes with little data

All 44 heroes had at least 57 builds with 200 or more games, so each returns five.
171 of the 220 listed builds are proven. Grey Talon has only one proven build.
Eight others have two: Holliday, Kelvin, Lash, Mirage, Paradox, Pocket, Silver
and Sinclair. Narrow filters show what thin data does:

| Filter | Hero | Result |
|---|---|---|
| Average rank 101 and up, 14 days | Baba | Five builds with 1 to 41 players, none proven |
| Average rank 101 and up, 14 days | Haze | Five builds with 25 to 323 players, none proven |
| Average rank 111 and up, one day | Baba, Kelvin | No builds, with a message saying so |
| Any rank, one hour | Haze | Five builds with 78 to 419 players, none proven |

Builds with fewer than 20 games never appear. The summary counts proven builds
among those shown. If Grey Talon's only proven build (581110) fails to load,
the summary says the proven build was unavailable. It says no build has clearly
beaten the average only when no score is positive. If no build can be read,
it suggests trying again later.
