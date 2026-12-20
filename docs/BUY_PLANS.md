# Draft buy plans reviewed for M3-3

These are optional counters alongside a core build. We kept the original eleven
Team0 drafts and buyers from December 17, 2026 UTC fixed across revisions. Each was
the first matching game by match ID under the original trait definitions.
The mixed example also requires no strong need after threat weighting. The sample covers
134,360 complete normal ranked or unranked games lasting at least 20 minutes without
a recorded abandonment. The planner only saw rosters, reviewed assets and December 3–16
matchup and purchase history. See [how ranking works](ARCHITECTURE.md#draft-buy-plan-m3-3).

## How often a draft calls for a counter

We replayed both versions for all six Team0 buyers in the first 1,000 games ordered
by DuckDB `hash(match_id)`. The 6,000 plans cover all 44 buyers. The first two
columns count plans reaching each weighted threshold. The last two count plans
that actually recommend a purchase for that need after item fit and the five-item
limit. A dual-purpose purchase counts once under its primary tag. Stalker, for
example, clears the buyer-specific purchase requirement for relatively few buyers.

| Need | Qualified before | Qualified now | Recommended before | Recommended now |
|---|---:|---:|---:|---:|
| Gun | 33.2% | 33.2% | 32.9% | 33.0% |
| Spirit | 39.3% | 39.3% | 39.3% | 39.2% |
| Melee | 3.6% | 3.6% | 3.4% | 3.5% |
| Healing | 39.2% | 39.2% | 37.0% | 37.7% |
| Control | 75.3% | 46.8% | 75.3% | 46.8% |
| Tank | 39.8% | 39.8% | 38.0% | 38.0% |
| Mobile | 69.8% | 38.1% | 67.7% | 36.7% |
| Flight | 38.2% | 38.2% | 35.9% | 37.3% |
| Stealth | 22.0% | 22.0% | 3.9% | 4.4% |

With the expanded control list and half votes for secondary effects, the old
threshold of 3 would qualify 5,951 of 6,000 plans. At 5.25, three
counters including the leader can qualify. Five enemies with full control votes
always qualify, even without a threat bonus. Mobile at 2.6
needs three ordinary votes or two with a counter bonus or tied lead. Neither
threshold was chosen using the winning purchases below.

The original cap dropped 103 flight and 29 stealth answers. With the revised
rules and raw weights it would drop 36 and 3. Dividing by each need's threshold
reduced those counts to 18 and 1. Before price ordering, a lone flyer ranked
first in 355 of 1,867 plans that included that flyer and at least one other
purchase. It outranked a need shared by three or more enemies in 317 of the
1,457 plans with both kinds of purchase. Both counts follow the plan's real order,
where item score and then ID settle equal needs. A lone flyer and two healers, for
example, both score exactly 1. Counting only clear leads gives 334 and 303.

Of the revised plans, 81 were empty, 655 had one item, 1,784 had two, 1,942
had three, 1,139 had four and 399 had five. All passed checks for price order,
availability, unique purchases, component reuse and named targets. All 662
Unstoppable purchases had at least four eligible enemies. There were 195
combined reasons and 389 purchases marked for separate payment.

Two review changes moved the Control rate. Checking control against
[the wiki](INTERACTIONS.md) raised it from 48.5% to 49.8%. Halving the votes of
Victor and Viscous and always counting five full-control enemies brought it to
46.8%. The score alone would qualify 44.9%. One draft with five such enemies still
gets no control item because five other needs rank higher.

Toxic Bullets and Decay answer both tanks and healing. When another item already
covers one of the two, they fill the other only if nothing else can. This answers
healing in 41 plans that previously skipped it and never pairs them with Healbane.

## How often winning players bought these items

For each plan, count a hit if a winning player of that hero bought at least one exact
listed item at any time, including items later sold. Component-only purchases do not count.
The comparison uses 52,630 separate games from December 18 before 14:04 UTC with
the same filters. Similar teams have at least three of the named trait, two flyers,
both melee specialists or one stealth hero. We kept the original comparison
groups fixed, including the 22 heroes with stun, sleep, root or silence for
Control. The revised plan itself uses the expanded control list.
Other teams fall below the same threshold. Each percentage below the summary table
measures a single item's purchase frequency among similar winners.

| Draft | Buyer | Similar winners | Any listed buy | Other winners | Any listed buy |
|---|---|---:|---:|---:|---:|
| Healing | Haze | 845 | 44.9% | 12,200 | 41.6% |
| Stun | Wraith | 1,062 | 32.2% | 3,911 | 34.0% |
| Gun | Bebop | 670 | 82.8% | 10,613 | 82.6% |
| Spirit | Venator | 6,515 | 66.4% | 3,502 | 60.7% |
| Flight | Kelvin | 146 | 16.4% | 2,154 | 10.4% |
| Stealth | Abrams | 1,806 | 91.1% | 7,626 | 90.3% |
| Tank | Infernus | 293 | 83.3% | 8,783 | 80.2% |
| Mobile | Mina | 2,147 | 52.2% | 5,966 | 51.3% |
| Control | Lash | 7,919 | 96.7% | 3,782 | 97.0% |
| Melee | McGinnis | 47 | 87.2% | 4,152 | 71.3% |

Giving each example equal weight, 65.3% of similar winners bought a listed item and
61.9% of other winners did. Stun and Control match slightly less often against similar
teams than against others. Don't pool the rows. The two sides contain different mixes
of heroes, which creates most of any pooled gap.

A game can contribute several different players. Longer plans match more easily.
Core purchases such as Tankbuster on Lash can match regardless of the opponents. Small groups, particularly melee and flight,
are noisy. This checks plausibility only. It does not measure an effect on wins,
exact order, or whether a player bought an item because of the opponents.

## Orders and reasons

### Healing · Haze · match 155777561

Team 0 includes Haze, Paige, Rem, Drifter, Shiv, Billy.

Team 1 includes Mina, Victor, Lady Geist, Mo & Krill, Abrams, Dynamo.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Midgame | Toxic Bullets | Weapon | 3 | 3,200 | passive | Stack bullet hits for max-health damage on Abrams and reduced healing on Dynamo. | 18.3% |
| Midgame | Spirit Resilience | Vitality | 3 | 3,200 | innate | Resist repeated spirit hits from Mina or Victor. | 22.0% |
| Late fights, build from Debuff Reducer | Unstoppable | Vitality | 4 | 6,400 | active | Activate before control from Mina or Abrams lands. | 13.7% |

### Stun · Wraith · match 155628034

Team 0 includes Pocket, Drifter, Wraith, Vindicta, Mo & Krill, Silver.

Team 1 includes Paige, Abrams, Holliday, Victor, Yamato, Seven.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Midgame | Toxic Bullets | Weapon | 3 | 3,200 | passive | Stack bullet hits for max-health damage on Abrams and reduced healing on Victor. | 32.2% |

### Gun · Bebop · match 155645199

Team 0 includes Seven, Lash, Bebop, Ivy, Pocket, Shiv.

Team 1 includes Mo & Krill, Wraith, Haze, Venator, The Doorman, Rat King.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Early fights | Stalker | Weapon | 2 | 1,600 | passive | Track Haze through walls only after a close-range weapon hit. | 30.1% |
| Early fights | Debuff Reducer | Vitality | 2 | 1,600 | passive | Shorten debuffs from Haze or Wraith. | 11.5% |
| Midgame | Bullet Resilience | Vitality | 3 | 3,200 | innate | Resist sustained gunfire from Haze or Wraith. | 12.4% |
| Midgame, build from Mystic Burst | Tankbuster | Spirit | 3 | 3,200 | passive | Land a heavy ability hit on Rat King or Mo & Krill for health-based damage. | 49.1% |

### Spirit · Venator · match 155622986

Team 0 includes Venator, The Doorman, Yamato, Seven, Calico, Dynamo.

Team 1 includes Infernus, Pocket, Victor, Lash, Apollo, Solomon.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Early fights | Slowing Bullets | Weapon | 2 | 1,600 | passive | Build up bullet hits to slow Pocket or Lash. | 23.9% |
| Midgame | Spirit Resilience | Vitality | 3 | 3,200 | innate | Resist repeated spirit hits from Pocket or Solomon. | 56.0% |

### Flight · Kelvin · match 155635278

Team 0 includes Warden, Paradox, Bebop, Kelvin, Drifter, Seven.

Team 1 includes Infernus, Abrams, Grey Talon, Venator, Ivy, Vindicta.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Early fights, build from Grit | Reactive Barrier | Vitality | 2 | 1,600 | passive | Gain a barrier against control from Infernus or Venator. | 2.7% |
| Midgame | Knockdown | Spirit | 3 | 3,200 | active | Cast early to stun Ivy or Vindicta in the air after a delay. | 15.1% |

### Stealth · Abrams · match 155622709

Team 0 includes Rem, Drifter, Violet, Celeste, Venator, Abrams.

Team 1 includes Shiv, Ivy, Haze, Silver, Lash, Paradox.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Early fights | Bullet Resist Shredder | Spirit | 2 | 1,600 | passive | Use spirit hits to lower bullet resist on Shiv or Silver. | 68.5% |
| Early fights | Slowing Hex | Spirit | 2 | 1,600 | active | Block Shiv’s Slice and Dice or Lash’s Grapple by casting first. | 6.3% |
| Early fights | Stalker | Weapon | 2 | 1,600 | passive | Track Haze through walls only after a close-range weapon hit. | 75.2% |
| Midgame | Bullet Resilience | Vitality | 3 | 3,200 | innate | Resist sustained gunfire from Silver or Haze. | 16.3% |
| Late fights | Phantom Strike | Vitality | 4 | 6,400 | active | Dive onto Ivy to pull them down. | 42.4% |

### Tank · Infernus · match 155729015

Team 0 includes Nurse Harrow, Infernus, Bebop, Calico, Billy, Wraith.

Team 1 includes Warden, Rat King, Viscous, Abrams, Mina, Solomon.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Midgame | Toxic Bullets | Weapon | 3 | 3,200 | passive | Stack bullet hits for max-health damage on Viscous and reduced healing on Abrams. | 83.3% |

### Mobile · Mina · match 155625650

Team 0 includes Venator, Graves, Mina, Celeste, Billy, Viscous.

Team 1 includes Lash, Seven, Baba, Infernus, Sinclair, Shiv.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Early fights | Slowing Hex | Spirit | 2 | 1,600 | active | Block Sinclair’s Spectral Assistant swap or Shiv’s Slice and Dice by casting first. | 3.5% |
| Early fights, build from Grit | Spirit Shielding | Vitality | 2 | 1,600 | passive | Gain a barrier after a spirit burst from Sinclair or Shiv. | 21.7% |
| Early fights, buy separately at full price | Reactive Barrier | Vitality | 2 | 1,600 | passive | Gain a barrier against control from Sinclair or Infernus. | 33.6% |

### Control · Lash · match 155622857

Team 0 includes Nurse Harrow, Infernus, Violet, Lady Geist, Billy, Lash.

Team 1 includes Apollo, Solomon, Celeste, Abrams, Rem, Warden.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Early fights | Healbane | Vitality | 2 | 1,600 | passive | Hit Abrams or Rem with spirit damage to reduce healing received. | 48.0% |
| Midgame | Spirit Resilience | Vitality | 3 | 3,200 | innate | Resist repeated spirit hits from Apollo or Celeste. | 8.1% |
| Midgame, build from Mystic Burst | Tankbuster | Spirit | 3 | 3,200 | passive | Land a heavy ability hit on Abrams or Warden for health-based damage. | 94.7% |
| Late fights, build from Debuff Reducer | Unstoppable | Vitality | 4 | 6,400 | active | Activate before control from Apollo or Celeste lands. | 15.6% |

### Melee · McGinnis · match 155631849

Team 0 includes Venator, Celeste, Lash, Paige, Shiv, McGinnis.

Team 1 includes Infernus, Wraith, Abrams, Billy, Nurse Harrow, Pocket.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Lane | Rebuttal | Vitality | 1 | 800 | innate | Reduce melee damage from Abrams or Billy. | 6.4% |
| Early fights | Healbane | Vitality | 2 | 1,600 | passive | Hit Abrams or Nurse Harrow with spirit damage to reduce healing received. | 51.1% |
| Early fights | Mystic Slow | Spirit | 2 | 1,600 | passive | Land spirit damage to slow Infernus or Wraith. | 63.8% |
| Early fights | Debuff Reducer | Vitality | 2 | 1,600 | passive | Shorten debuffs from Abrams or Billy. | 6.4% |

### Mixed · Paradox · match 155636511

Team 0 includes Rem, Paradox, Paige, Victor, Silver, Lady Geist.

Team 1 includes Rat King, Nurse Harrow, Mirage, Seven, Bebop, Celeste.

No special counter purchase needed. Follow your usual build.
