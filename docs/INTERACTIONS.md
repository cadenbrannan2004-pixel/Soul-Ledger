# Ability and item interactions

The [Deadlock Wiki](https://deadlock.wiki) decides how abilities and items interact
([ADR-015](DECISIONS.md#adr-015-keep-draft-counters-separate-from-standalone-build-ranking)).
The live API decides numbers such as costs, durations and percentages. Where the wiki
contradicts the API or something the owner confirmed, keep the current behavior and
list the conflict here. For the two Singularity cases below, the wiki's
ability-specific trigger lists take precedence over general tooltip wording.
Code and tests never contact the wiki.

## How each rule was checked

**Read** means the page's own text was seen on December 19, 2026:

| Page | What it settled |
|---|---|
| [Reactive Barrier](https://deadlock.wiki/Reactive_Barrier) | Abilities that trigger it |
| [Indomitable](https://deadlock.wiki/Indomitable) | Abilities that trigger it, and which control it misses |
| [Debuff Reducer](https://deadlock.wiki/Debuff_Reducer) | Abilities whose effects it shortens |
| [Unstoppable](https://deadlock.wiki/Unstoppable) | Abilities it suppresses, and a table of item effects |
| [Cloak of Opportunity](https://deadlock.wiki/Cloak_of_Opportunity), [Unstable Concoction](https://deadlock.wiki/Unstable_Concoction) | Street Brawl only |

The site then blocked automated requests. Don't work around the block.
**Quoted** means an ordinary web search on the same date quoted the page. That is
weaker evidence, because the search can shorten the text or show an old revision.
**Unconfirmed** means neither. Open those links in a browser to check them.

## Control

A hero counts as control when the Reactive Barrier or Indomitable page lists one of
their abilities. The Debuff Reducer and Unstoppable pages also list plain slows, so
they can't decide this alone. That gives 37 of the 44 heroes. Calico, Kelvin,
McGinnis, Pocket, Rat King, Shiv and Yamato are on neither list.

Each protection works on all 37 except these:

| Protection | Misses | Why |
|---|---|---|
| Debuff Reducer | Dynamo, Apollo | Singularity and Itani Lo Sahn are not listed |
| Debuff Reducer | Bebop | Grapple Arm is listed only for its brief slow and upgrade debuff, not its pull |
| Reactive Barrier | Nurse Harrow | Lurking Terrors is not listed |
| Unstoppable | None | |
| Indomitable | Dynamo, Apollo | The page says Singularity and Itani Lo Sahn do not trigger it |

Control from Drifter (Rend, tier 3) and Lady Geist (Soul Exchange, tier 2) needs an
upgrade. Paradox's Time Wall silence needs tier 2, but Paradoxical Swap triggers the
other protections from the start. Debuff resistance doesn't shorten the swap.

### What the check changed

| Hero | Before | Now |
|---|---|---|
| Mirage | Not control | Half-weight control. Dust Devil works with all four protections. Djinn's Mark adds a brief stun at tier 3 |
| Silver | Reactive Barrier from the owner's answer | The wiki confirms Boot Kick for all four protections |
| Billy | Debuff Reducer not credited | Credited. Bashdown is listed, though Chain Gang is not |
| The Doorman | Debuff Reducer not credited | Credited for the stuns from Luggage Cart (tier 3) and Hotel Guest (tier 2) |
| Paradox | Always labeled “after upgrade” | Labeled only for Debuff Reducer |

Half weight is our judgment. It covers control that needs an upgrade or a condition,
lasts under 0.75s, or only limits movement. The wiki confirms which effects need an
upgrade, not how much they matter. These nine heroes get half a vote:

| Hero | Why |
|---|---|
| Drifter, Lady Geist | The silence needs an upgrade |
| Paradox | Upgraded silence and a swap |
| Mirage | A 0.2s lift and a 0.3s hold. The mark's 0.5s stun needs tier 3 |
| Viscous | A 0.5s stun |
| Deadman Danny | A grab with a 0.5s stun |
| Victor | The stun only comes after he takes lethal damage |
| Bebop | A hook |
| Silver | A brief immobilize and a movement lock |

Durations come from the live API.

### Vortex Web

The [Unstoppable page](https://deadlock.wiki/Unstoppable) lists a root and
a movement slow. The [live tooltip data](https://api.deadlock-api.com/v1/assets/items)
for Vortex Web (1152158042), checked December 20, 2026, agrees. The active
lists `StatusEffectImmobilize` and `SlowPercent` alongside the description
of Slowing Hex. The [shop table](ITEM_TAGS.md) tags both the mobility
lock and the movement slow.

## Conflicts left alone

| Topic | Wiki | Other source | Current behavior |
|---|---|---|---|
| Singularity and Indomitable | Does not trigger it | The live tooltips say the next stun is cleansed and that Singularity applies a stun | Follows the wiki |
| Singularity, Itani Lo Sahn and Debuff Reducer | Not listed | The live tooltip says it shortens all negative effects | Follows the wiki |

Nothing seen contradicts the owner's earlier answers on Leech, Celestial Blessing,
Stalker, Lash and Knockdown, Baba and Slowing Hex, the mixed-damage heroes or Billy.

## Quoted by a web search

The [live tooltip](https://api.deadlock-api.com/v1/assets/items) agrees with the
quoted Heroic Aura text. Its reason now includes nearby friendly units.

| Rule | What the search quoted |
|---|---|
| Heroic Aura protects nearby friendly units, including the buyer | [Heroic Aura](https://deadlock.wiki/Heroic_Aura) grants bullet resist to nearby friendly units |
| Slowing Hex blocks Wraith's Project Mind | Wraith's page says Slowing Hex disables it |
| Slowing Hex blocks Lash's Grapple and the teleport in Pocket's Flying Cloak | [Vortex Web](https://deadlock.wiki/Vortex_Web) lists both, only the second activation for Pocket |
| Slowing Hex blocks Sinclair's Spectral Assistant swap | [Slowing Hex](https://deadlock.wiki/Slowing_Hex) lists its second activation |
| Vyper's slide stays usable | Slowing Hex does not disable passives such as Slither |
| Baba loses the charged jump only | The high jump charge is disabled while Granny Long Legs is active |
| Knockdown answers flight | [Knockdown](https://deadlock.wiki/Knockdown) stuns longer in the air |
| Stalker tracks after a close-range hit | [Stalker](https://deadlock.wiki/Stalker) has an 8m trigger and reveals wounded enemies through walls |

## Unconfirmed

These rest on the live API text, our review or the owner. Nothing changed.

- [Slowing Hex](https://deadlock.wiki/Slowing_Hex) blocking Flame Dash, Leaping Slash, Slice and
  Dice, Flying Slash, Dust Devil, Sanguine Retreat, Stalker's Mark and Flawless Advance.
  The search named Shiv on the page without naming the ability. The live API marks all
  eight casts as movement abilities, with Stalker's Mark marked on its separate teleport
  step, and the Slowing Hex tooltip silences movement-based abilities.
- [Celestial Blessing](https://deadlock.wiki/Celestial_Blessing) cleansing the buyer. The
  search quoted a cleanse for the team without naming the buyer. The owner confirms both.
- Haze as the only stealth hero, and Stalker tracking her while hidden.
- The four flight heroes, ten healing heroes and fourteen mobile heroes.
- The resist theft in the [Shadow Strike](https://deadlock.wiki/Shadow_Strike) override.

The Unstoppable page's table covers 23 items. Its slows, silences and disarms match our
tags. Its stuns and freezes have no tag because no counter rule uses them.
