# Hero-select traits

Rules use [signature ability text and properties](https://api.deadlock-api.com/v1/assets/items).
Each judgment describes a draft tendency. Mixed heroes do not vote for either damage defense.
B/A/M shows median percentages from bullet, ability and melee sources, with player games in parentheses.
Ability sources can deal weapon damage. Shares are separate medians and omit other sources.
See [sampling and limitations](ARCHITECTURE.md#draft-buy-plan-m3-3).

Banish 1, Brief lift 1, Brief stun 1, Chain 1, Disarm 1, Fear 1, Flight 4, Grab 1, Gun 7, Healing 10, Hex 2, Hook 1, Lift 1, Melee 2, Mixed 14, Mobile 14, Movement lock 1, Petrify 1, Root 5, Silence 5, Sleep 2, Spirit 21, Stealth 1, Stun 11, Stun after death 1, Swap 1, Tank 8, Tether 1, Time stop 1, Upgraded silence 3.

| Hero | Rule evidence | Judgment | B/A/M | Why |
|---|---|---|---|---|
| Abrams | Healing (Siphon Life), Stun (Seismic Impact) | Melee, Tank | 18/25/49 (27) | Shoulder Charge sets up punches. Infernal Resilience regenerates incoming damage. |
| Apollo | Time stop (Itani Lo Sahn) | Spirit, Mobile | 7/88/2 (27) | Flawless Advance lunges scale with spirit. Riposte provides another dash. |
| Baba | Hex (Feed The Birds), Silence (Baba's Brew) | Spirit, Mobile | 5/74/17 (27) | Threadsap deals spirit damage. Granny Long Legs adds speed and jump height. Brew can roll silence. |
| Bebop | Hook (Grapple Arm) | Spirit | 14/74/12 (22) | Sticky Bomb and Hyper Beam outweigh the melee uppercut. |
| Billy | Chain (Chain Gang) | Melee | 20/34/42 (26) | Bashdown and Blasted reward punches. Chain Gang limits movement. |
| Calico | — | Mixed, Mobile | 20/49/22 (26) | Leaping Slash mixes melee with Gloom Bombs. Ava hides the minimap icon only. Slash heals a small amount. |
| Celeste | Silence (Dazzling Trick) | Spirit | 14/81/2 (28) | Light Eater and Radiant Daggers deal spirit damage. Dazzling Trick silences on barrier break. |
| Deadman Danny | Flight (Chimera Mk1), Grab (Close The Deal) | Mixed | 37/62/0 (23) | Jettison Fuel mixes weapon and spirit damage. Chimera’s failed dive can stun its user. |
| Drifter | Upgraded silence (Rend) | Mixed, Mobile | 30/41/24 (28) | Rend mixes melee and spirit. Stalker’s Mark closes gaps. Eternal Night limits vision without invisibility. |
| Dynamo | Healing (Rejuvenating Aurora), Stun (Singularity) | Mixed | 20/70/4 (22) | Singularity and Kinetic Pulse threaten control first. Low gun share alone cannot establish a damage carry. |
| Graves | Root (Grasping Hands) | Spirit | 14/81/3 (27) | Deadheads repeatedly deal spirit damage and Grasping Hands controls space. |
| Grey Talon | Flight (Rain of Arrows), Silence (Spirit Snare), Stun (Guided Owl) | Spirit | 21/72/1 (23) | Charged Shot and Guided Owl complement a short multishot window. Spirit Snare curses. |
| Haze | Sleep (Sleep Dagger), Stealth (Smoke Bomb) | Gun | 79/19/1 (23) | Fixation and Bullet Dance amplify gunfire. Smoke Bomb hides her before engagement. |
| Holliday | Stun (Spirit Lasso) | Gun | 53/43/3 (23) | Crackshot rewards headshots. Bounce Pad can launch anyone and is not sustained flight. |
| Infernus | Stun (Concussive Combustion) | Spirit, Mobile | 22/75/1 (29) | Afterburn rewards repeated hits with spirit burn. Flame Dash escapes or engages. |
| Ivy | Flight (Air Drop), Stun (Stone Form) | Mixed | 36/60/3 (22) | Air Drop and Stone Form provide utility. Replication needs a healing source and Stone Form heals briefly. |
| Kelvin | Healing (Frozen Shelter) | Mixed | 12/80/3 (26) | Arctic Beam and Frost Grenade mix damage with support. Ice Path creates temporary terrain. |
| Lady Geist | Healing (Life Drain), Upgraded silence (Soul Exchange) | Spirit | 7/77/1 (31) | Essence Bomb and Malice supply repeated casts. Life Drain provides sustain. Soul Exchange swaps health. |
| Lash | Stun (Death Slam) | Spirit, Mobile | 11/81/3 (27) | Grapple resets aerial movement for Ground Strike. Flog healing needs targets. Brief dives differ from hovering. |
| McGinnis | Healing (Medicinal Specter) | Spirit | 17/81/1 (21) | Mini Turret and Heavy Barrage support a caster default despite possible gun builds. |
| Mina | Silence (Nox Nostra) | Spirit, Mobile | 12/85/1 (28) | Love Bites adds spirit bursts. Sanguine Retreat provides a brief recast escape. |
| Mirage | Brief lift (Dust Devil) | Mixed, Mobile | 30/64/2 (30) | Djinn’s Mark mixes shot buildup and ability damage. Dust Devil moves him and briefly lifts enemies. Traveler lists ways to stop him. |
| Mo & Krill | Disarm (Sand Blast), Healing (Scorn), Stun (Combo) | Spirit, Tank | 12/80/3 (24) | Scorn and Combo pair sustain with ability damage. Burrow adds armor and Combo can permanently grow health. |
| Nurse Harrow | Fear (Lurking Terrors), Healing (Healing Needles) | Mixed | 28/68/2 (31) | Healing Needles and Wretched Vapors support allies. Leech Therapy adds spirit damage. |
| Paige | Root (Captivating Read), Stun (Rallying Charge) | Mixed | 17/77/2 (26) | Bookwyrm deals spirit damage but Plot Armor and Rallying Charge support allies. The long-range heal is conditional. |
| Paradox | Swap (Paradoxical Swap), Upgraded silence (Time Wall) | Mixed | 30/67/1 (25) | Kinetic Carbine scales with weapon damage but deals spirit damage. Swap is displacement. |
| Pocket | — | Spirit, Mobile | 14/80/3 (24) | Barrage and Affliction pressure groups. Flying Cloak enables teleporting. |
| Rat King | — | Gun, Tank | 80/13/4 (28) | Scrap Grenade deals bullet damage. Royal Pestments scales with max health and deflects shots. |
| Rem | Healing (Tag Along), Sleep (Naptime) | Mixed | 15/78/3 (23) | Tag Along and Lil Helpers focus on support. Naptime causes sleep. |
| Seven | Stun (Static Charge) | Spirit | 18/80/1 (24) | Lightning Ball and Storm Cloud sustain area damage. Power Surge adds shock to bullets. |
| Shiv | — | Spirit, Tank, Mobile | 13/79/3 (27) | Serrated Knives bleed and Slice and Dice dashes. Bloodletting defers and clears damage. |
| Silver | Movement lock (Entangling Bola) | Gun, Tank | 55/16/29 (24) | Slam Fire empowers shots. Lycan Curse gives max health and shifts her toward melee. |
| Sinclair | Hex (Rabbit Hex) | Spirit, Mobile | 14/84/1 (25) | Vexing Bolt gains a second caster. Spectral Assistant allows swaps. Copied ultimates are unknown. |
| Solomon | Root (Rook Battery) | Spirit | 8/89/1 (25) | Setup Bishop and Rook Battery deal spirit damage. Develop Queen has a stun property but lacks base text. |
| The Doorman | Banish (Hotel Guest) | Spirit | 17/76/5 (25) | Call Bell and Luggage Cart supply spirit damage. Doorway is shared terrain. |
| Venator | Root (Hex-Lined Snap Trap) | Gun | 68/4/8 (29) | Gutshot and Ira Domini deal weapon damage. The final stake also deals pure damage. |
| Victor | Healing (Jumpstart), Stun after death (Shocking Reanimation) | Spirit, Tank | 14/81/4 (24) | Aura of Suffering and Pain Battery deal spirit damage. Reanimation gives him another health pool. |
| Vindicta | Flight (Flight), Tether (Stake) | Mixed | 40/55/1 (21) | Flight boosts shots with spirit damage. Assassinate and sustained fire both matter. |
| Violet | Silence (Abstract Landscape), Stun (Still Life) | Spirit | 19/78/1 (21) | Flow State and Still Life deal spirit damage. Abstract Landscape punishes leaving. |
| Viscous | Brief stun (Goo Ball) | Mixed, Tank | 12/67/18 (21) | Puddle Punch deals melee damage. Goo Ball grants both resists. The Cube protects a single target briefly. |
| Vyper | Petrify (Petrifying Bola) | Gun, Mobile | 53/46/1 (31) | Slither extends slides while shooting. Slows can hinder pursuit even if ability locks miss slides. |
| Warden | Healing (Last Stand), Root (Binding Word) | Mixed, Tank | 46/47/3 (27) | Willpower and Last Stand supply protection and sustain alongside weapon fire. |
| Wraith | Lift (Telekinesis) | Gun, Mobile | 42/57/1 (24) | Full Auto and weapon hits fuel Card Trick. Project Mind is a direct escape. |
| Yamato | — | Spirit, Mobile | 13/70/18 (22) | Power Slash and Crimson Slash complement Flying Slash pursuit. A small hit heal and kill resets are conditional. |

Generated by the [patch audit](../scripts/audit_item_tags.py).
