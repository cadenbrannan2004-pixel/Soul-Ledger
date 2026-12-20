# Draft buy plans reviewed for M3-3

These are optional counters alongside a core build. Each example uses the first matching
Team0 draft by match ID for the chosen buyer and enemy mix on December 17, 2026 UTC.
The mixed example also requires no strong need after threat weighting. The sample covers
134,360 complete normal ranked or unranked games lasting at least 20 minutes without
a recorded abandonment. The planner only saw rosters, reviewed assets and December 3–16
matchup and purchase history. See [how ranking works](ARCHITECTURE.md#draft-buy-plan-m3-3).

A separate check ran all six Team0 buyers in 1,000 games across all 44 heroes.
Of 6,000 plans, 13 were empty, 267 had one item, 1,001 had two, 1,992 had three,
1,868 had four and 859 had five. Each plan passed checks for price order,
availability, unique purchases, distinct component paths and named targets.

## How often winning players bought these items

For each plan, count a hit if a winning player of that hero bought at least one exact
listed item at any time, including items later sold. Component-only purchases do not count.
The comparison uses 52,630 separate games from December 18 before 14:04 UTC with
the same filters. Similar teams have at least three of the named trait, two flyers,
both melee specialists or one stealth hero. Control groups stun, sleep, root and silence.
Other teams fall below the same threshold. Each percentage below the summary table
measures a single item's purchase frequency among similar winners.

| Draft | Buyer | Similar winners | Any listed buy | Other winners | Any listed buy |
|---|---|---:|---:|---:|---:|
| Healing | Haze | 845 | 62.0% | 12,200 | 58.9% |
| Stun | Wraith | 1,062 | 35.7% | 3,911 | 37.5% |
| Gun | Bebop | 670 | 82.8% | 10,613 | 82.6% |
| Spirit | Venator | 6,515 | 69.0% | 3,502 | 63.2% |
| Flight | Kelvin | 146 | 26.7% | 2,154 | 22.2% |
| Stealth | Abrams | 1,806 | 90.0% | 7,626 | 89.8% |
| Tank | Infernus | 293 | 85.3% | 8,783 | 83.5% |
| Mobile | Mina | 2,147 | 29.2% | 5,966 | 24.7% |
| Control | Lash | 7,919 | 97.1% | 3,782 | 97.5% |
| Melee | McGinnis | 47 | 83.0% | 4,152 | 68.1% |

Across the ten nonempty examples, 16,220 of 21,450 similar winning player games
(75.6%) had a match. In the other groups it was 42,283 of 62,689
(67.4%). Giving each draft equal weight yields 66.1% and 62.8%, respectively. A game can contribute several different players. Larger groups and
longer plans influence the pooled rate. Core purchases such as Tankbuster on Lash
can match regardless of the opponents. Small groups, particularly melee and flight,
are noisy. This checks plausibility only. It does not measure an effect on wins,
exact order, or whether a player bought an item because of the opponents.

## Orders and reasons

### Healing · Haze · match 155777561

Team 0 includes Haze, Paige, Rem, Drifter, Shiv, Billy.

Team 1 includes Mina, Victor, Lady Geist, Mo & Krill, Abrams, Dynamo.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Early fights | Slowing Hex | Spirit | 2 | 1,600 | active | Slow Mina before an escape and lock movement abilities. | 32.3% |
| Midgame | Toxic Bullets | Weapon | 3 | 3,200 | passive | Build up bullet hits to cut healing on Abrams or Dynamo. | 18.3% |
| Midgame | Spirit Resilience | Vitality | 3 | 3,200 | innate | Resist repeated spirit hits from Mina or Victor. | 22.0% |
| Late fights, build from Debuff Reducer | Unstoppable | Vitality | 4 | 6,400 | active | Activate ahead of control from Mina or Abrams, before you get stunned. | 13.7% |

### Stun · Wraith · match 155628034

Team 0 includes Pocket, Drifter, Wraith, Vindicta, Mo & Krill, Silver.

Team 1 includes Paige, Abrams, Holliday, Victor, Yamato, Seven.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Early fights, build from Grit | Reactive Barrier | Vitality | 2 | 1,600 | passive | Gain a barrier against control from Paige or Abrams. | 5.5% |
| Midgame | Toxic Bullets | Weapon | 3 | 3,200 | passive | Build up bullet hits to bleed Abrams or Victor for max-health damage. | 32.2% |

### Gun · Bebop · match 155645199

Team 0 includes Seven, Lash, Bebop, Ivy, Pocket, Shiv.

Team 1 includes Mo & Krill, Wraith, Haze, Venator, The Doorman, Rat King.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Early fights | Debuff Reducer | Vitality | 2 | 1,600 | passive | Shorten debuffs from Haze or Venator. | 11.5% |
| Early fights | Stalker | Weapon | 2 | 1,600 | passive | Hit Haze with close gunfire to track the wound through walls. | 30.1% |
| Midgame | Bullet Resilience | Vitality | 3 | 3,200 | innate | Resist sustained gunfire from Haze or Wraith. | 12.4% |
| Midgame, build from Mystic Burst | Tankbuster | Spirit | 3 | 3,200 | passive | Land a heavy ability hit on Rat King or Mo & Krill for health-based damage. | 49.1% |

### Spirit · Venator · match 155622986

Team 0 includes Venator, The Doorman, Yamato, Seven, Calico, Dynamo.

Team 1 includes Infernus, Pocket, Victor, Lash, Apollo, Solomon.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Early fights | Slowing Bullets | Weapon | 2 | 1,600 | passive | Build up bullet hits to slow Pocket or Lash. | 23.9% |
| Early fights | Debuff Reducer | Vitality | 2 | 1,600 | passive | Shorten debuffs from Solomon or Lash. | 13.1% |
| Midgame | Spirit Resilience | Vitality | 3 | 3,200 | innate | Resist repeated spirit hits from Pocket or Solomon. | 56.0% |

### Flight · Kelvin · match 155635278

Team 0 includes Warden, Paradox, Bebop, Kelvin, Drifter, Seven.

Team 1 includes Infernus, Abrams, Grey Talon, Venator, Ivy, Vindicta.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Early fights, build from Grit | Reactive Barrier | Vitality | 2 | 1,600 | passive | Gain a barrier against control from Infernus or Venator. | 2.7% |
| Early fights | Slowing Hex | Spirit | 2 | 1,600 | active | Slow Infernus before an escape and lock movement abilities. | 14.4% |
| Midgame | Knockdown | Spirit | 3 | 3,200 | active | Cast early to stun Ivy or Vindicta in the air after a delay. | 15.1% |

### Stealth · Abrams · match 155622709

Team 0 includes Rem, Drifter, Violet, Celeste, Venator, Abrams.

Team 1 includes Shiv, Ivy, Haze, Silver, Lash, Paradox.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Early fights | Bullet Resist Shredder | Spirit | 2 | 1,600 | passive | Use spirit hits to lower bullet resist on Shiv or Silver. | 68.5% |
| Early fights | Slowing Hex | Spirit | 2 | 1,600 | active | Slow Shiv or Lash before an escape and lock movement abilities. | 6.3% |
| Early fights | Debuff Reducer | Vitality | 2 | 1,600 | passive | Shorten debuffs from Ivy or Lash. | 20.2% |
| Early fights | Stalker | Weapon | 2 | 1,600 | passive | Hit Haze with close gunfire to track the wound through walls. | 75.2% |
| Midgame | Bullet Resilience | Vitality | 3 | 3,200 | innate | Resist sustained gunfire from Silver or Haze. | 16.3% |

### Tank · Infernus · match 155729015

Team 0 includes Nurse Harrow, Infernus, Bebop, Calico, Billy, Wraith.

Team 1 includes Warden, Rat King, Viscous, Abrams, Mina, Solomon.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Early fights, build from Grit | Reactive Barrier | Vitality | 2 | 1,600 | passive | Gain a barrier against control from Viscous or Solomon. | 6.1% |
| Midgame | Toxic Bullets | Weapon | 3 | 3,200 | passive | Build up bullet hits to bleed Viscous or Abrams for max-health damage. | 83.3% |

### Mobile · Mina · match 155625650

Team 0 includes Venator, Graves, Mina, Celeste, Billy, Viscous.

Team 1 includes Lash, Seven, Baba, Infernus, Sinclair, Shiv.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Early fights, build from Grit | Spirit Shielding | Vitality | 2 | 1,600 | passive | Gain a barrier after a spirit burst from Sinclair or Shiv. | 21.7% |
| Early fights | Slowing Hex | Spirit | 2 | 1,600 | active | Slow Sinclair or Shiv before an escape and lock movement abilities. | 3.5% |
| Early fights | Debuff Reducer | Vitality | 2 | 1,600 | passive | Shorten debuffs from Infernus or Seven. | 6.4% |

### Control · Lash · match 155622857

Team 0 includes Nurse Harrow, Infernus, Violet, Lady Geist, Billy, Lash.

Team 1 includes Apollo, Solomon, Celeste, Abrams, Rem, Warden.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Early fights | Healbane | Vitality | 2 | 1,600 | passive | Hit Abrams or Rem with spirit damage to reduce healing received. | 48.0% |
| Early fights | Cold Front | Spirit | 2 | 1,600 | active | Slow Apollo at close range. | 10.9% |
| Midgame | Spirit Resilience | Vitality | 3 | 3,200 | innate | Resist repeated spirit hits from Apollo or Celeste. | 8.1% |
| Midgame, build from Mystic Burst | Tankbuster | Spirit | 3 | 3,200 | passive | Land a heavy ability hit on Abrams or Warden for health-based damage. | 94.7% |
| Late fights, build from Debuff Reducer | Unstoppable | Vitality | 4 | 6,400 | active | Activate ahead of control from Celeste or Abrams, before you get stunned. | 15.6% |

### Melee · McGinnis · match 155631849

Team 0 includes Venator, Celeste, Lash, Paige, Shiv, McGinnis.

Team 1 includes Infernus, Wraith, Abrams, Billy, Nurse Harrow, Pocket.

| Timing | Buy | Slot | Tier | Souls | Mode | Reason | Bought |
|---|---|---|---:|---:|---|---|---:|
| Lane | Rebuttal | Vitality | 1 | 800 | innate | Reduce melee damage from Abrams or Billy. | 6.4% |
| Early fights | Mystic Slow | Spirit | 2 | 1,600 | passive | Land spirit damage to slow Infernus or Wraith. | 63.8% |
| Early fights | Healbane | Vitality | 2 | 1,600 | passive | Hit Abrams or Nurse Harrow with spirit damage to reduce healing received. | 51.1% |

### Mixed · Paradox · match 155636511

Team 0 includes Rem, Paradox, Paige, Victor, Silver, Lady Geist.

Team 1 includes Rat King, Nurse Harrow, Mirage, Seven, Bebop, Celeste.

No special counter purchase needed. Follow your usual build.
