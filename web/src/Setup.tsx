import { Button } from "@base-ui/react/button";
import { Input } from "@base-ui/react/input";
import { Select } from "@base-ui/react/select";
import { useEffect, useRef, useState } from "react";
import { useHeroes } from "./api";
import { Art } from "./art";
import { sideNames, type Draft, type Hero } from "./model";
import { CommunityBuilds } from "./Recommendations";
import { PlayerHeading, Results } from "./Results";

type Side = NonNullable<Draft["side"]> | "unknown";
const sides: { value: Side; label: string }[] = [
  { value: "unknown", label: "I don't know" },
  { value: "Team0", label: sideNames.Team0 },
  { value: "Team1", label: sideNames.Team1 },
];

function Choice<T extends number | string>({
  label,
  items,
  value,
  onChange,
}: {
  label: string;
  items: { value: T; label: string }[];
  value: T | null;
  onChange: (value: T) => void;
}) {
  return (
    <Select.Root<T>
      items={items}
      value={value}
      disabled={!items.length}
      onValueChange={(v) => {
        if (v !== null) onChange(v);
      }}
    >
      <div className="choice">
        <Select.Label>{label}</Select.Label>
        <Select.Trigger>
          <Select.Value placeholder="Pick a hero" />
          <Select.Icon aria-hidden>⌄</Select.Icon>
        </Select.Trigger>
      </div>
      <Select.Portal>
        <Select.Positioner sideOffset={6} alignItemWithTrigger={false}>
          <Select.Popup className="panel menu">
            <Select.List>
              {items.map((item) => (
                <Select.Item key={item.value} value={item.value}>
                  <Select.ItemText>{item.label}</Select.ItemText>
                  <Select.ItemIndicator>✓</Select.ItemIndicator>
                </Select.Item>
              ))}
            </Select.List>
          </Select.Popup>
        </Select.Positioner>
      </Select.Portal>
    </Select.Root>
  );
}

const empty: (Hero | null)[] = Array(12).fill(null);
const teams = ["Your team", "Enemy team"];

export function Setup({
  onHeroChange,
}: {
  onHeroChange: (hero: Hero | null) => void;
}) {
  const { data: heroes, error, retry, heading } = useHeroes();
  const [picks, setPicks] = useState(empty);
  const [mine, setMine] = useState(0);
  const [side, setSide] = useState<Side>("unknown");
  const [active, setActive] = useState(0);
  const [query, setQuery] = useState("");
  const [draft, setDraft] = useState<Draft>();
  const [browse, setBrowse] = useState(false);
  const browseButton = useRef<HTMLButtonElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const submit = useRef<HTMLButtonElement>(null);

  const player = picks[mine];
  useEffect(() => onHeroChange(player), [player, onHeroChange]);

  if (!heroes)
    return (
      <main className="setup">
        <div className="heading">
          <h1 ref={heading} tabIndex={-1}>
            Hero select
          </h1>
        </div>
        <div className="panel notice" role="status">
          {error ?? "Loading heroes…"}
          {error && <Button onClick={retry}>Retry</Button>}
        </div>
      </main>
    );
  if (draft)
    return (
      <Results
        draft={draft}
        heroes={heroes}
        onEdit={() => {
          setDraft(undefined);
          requestAnimationFrame(() => submit.current?.focus());
        }}
      />
    );

  const selected = new Set(picks.flatMap((h) => (h ? [h.id] : [])));
  const available = heroes.filter((h) =>
    h.name.toLowerCase().includes(query.trim().toLowerCase()),
  );
  const first = available.find((h) => !selected.has(h.id));
  const ready = active === -1;

  if (browse && player)
    return (
      <main className="setup results">
        <PlayerHeading
          player={player}
          onEdit={() => {
            setBrowse(false);
            requestAnimationFrame(() => browseButton.current?.focus());
          }}
        />
        <CommunityBuilds
          heroes={heroes}
          heroId={player.id}
          enemies={
            picks.slice(6).every(Boolean)
              ? picks.slice(6).map((h) => h!.id)
              : undefined
          }
        />
      </main>
    );

  function changeSlot(index: number, hero: Hero | null) {
    const next = picks.map((p, i) => (i === index ? hero : p));
    setPicks(next);
    setQuery("");
    // Continue on the chosen team, wrapping to earlier gaps as needed.
    const following = next.indexOf(null, index + 1);
    const nextIndex = !hero
      ? index
      : following < 0
        ? next.indexOf(null)
        : following;
    setActive(nextIndex);
    if (nextIndex === -1) requestAnimationFrame(() => submit.current?.focus());
  }

  function predict() {
    if (!ready || !player) return;
    const ids = Array.from(selected);
    setDraft({
      your_team: ids.slice(0, 6),
      enemy_team: ids.slice(6),
      hero_id: player.id,
      side: side === "unknown" ? null : side,
    });
  }

  return (
    <main className="setup">
      <div className="draftTop">
        <Button className="skip" onClick={() => search.current?.focus()}>
          Jump to hero search
        </Button>
        <div className="row heading">
          <div>
            <h1 ref={heading} tabIndex={-1}>
              Hero select
            </h1>
          </div>
          <Button
            className="browse"
            ref={browseButton}
            disabled={!player}
            onClick={() => setBrowse(true)}
          >
            Browse builds
          </Button>
          <div className="controls">
            <Choice
              label="Your hero"
              items={picks
                .slice(0, 6)
                .flatMap((h, i) => (h ? [{ value: i, label: h.name }] : []))}
              value={player ? mine : null}
              onChange={setMine}
            />
            <Choice
              label="Your side"
              items={sides}
              value={side}
              onChange={setSide}
            />
            <Button
              ref={submit}
              className="primary"
              disabled={!ready}
              onClick={predict}
            >
              View matchup <span aria-hidden>→</span>
            </Button>
          </div>
        </div>
        <div className="lineups">
          {teams.map((title, t) => {
            const slots = picks.slice(t * 6, t * 6 + 6);
            return (
              <section key={title} className={t ? "enemy" : "friendly"}>
                <h2 className="team">
                  {title}
                  <span>{slots.filter(Boolean).length} / 6</span>
                </h2>
                <div className="cards">
                  {slots.map((hero, j) => {
                    const i = t * 6 + j;
                    return (
                      <Button
                        key={i}
                        className="slot"
                        aria-current={i === active ? "step" : undefined}
                        aria-label={`${title}, slot ${j + 1}${i === mine ? ", you" : ""}: ${hero ? "Remove " + hero.name : "Choose hero"}`}
                        onClick={(e) => {
                          changeSlot(i, null);
                          if (e.detail === 0) search.current?.focus();
                        }}
                      >
                        {hero ? (
                          <>
                            <Art asset={hero} portrait />
                            <span className="caption">{hero.name}</span>
                            <span className="remove" aria-hidden>
                              ×
                            </span>
                          </>
                        ) : (
                          <span aria-hidden className="plus">
                            +
                          </span>
                        )}
                        {i === mine && <span className="you">You</span>}
                      </Button>
                    );
                  })}
                </div>
              </section>
            );
          })}
        </div>
        <div className="row tools">
          <h2 aria-live="polite">
            {ready
              ? "Teams ready"
              : active === mine
                ? "Pick your hero"
                : active < 6
                  ? "Pick a teammate"
                  : "Pick an enemy"}
            <span className="srOnly"> · {selected.size} of 12 selected</span>
          </h2>
          <Button
            className="reset"
            disabled={!selected.size}
            onClick={() => {
              setPicks(empty);
              setActive(0);
              setMine(0);
              setSide("unknown");
              setQuery("");
            }}
          >
            Reset
          </Button>
          <div className="search">
            <svg
              aria-hidden
              width="18"
              height="18"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <circle cx="10" cy="10" r="7" />
              <path d="m15 15 6 6" />
            </svg>
            <Input
              type="search"
              ref={search}
              aria-label="Search heroes"
              placeholder="Search"
              enterKeyHint="go"
              value={query}
              onValueChange={setQuery}
              onKeyDown={(e) => {
                if (e.nativeEvent.isComposing || e.repeat) return;
                if (e.key === "Enter" && first && query.trim() && !ready) {
                  e.preventDefault();
                  changeSlot(active, first);
                }
              }}
            />
          </div>
        </div>
      </div>
      <div className="pool">
        {available.map((hero) => {
          const taken = selected.has(hero.id);
          return (
            <Button
              key={hero.id}
              className="portrait"
              disabled={taken || ready}
              aria-label={hero.name}
              data-taken={taken || undefined}
              onClick={(e) => {
                changeSlot(active, hero);
                if (e.detail === 0) search.current?.focus();
              }}
            >
              <Art asset={hero} portrait />
              <span className="caption">{hero.name}</span>
              {taken && (
                <span aria-hidden className="check">
                  ✓
                </span>
              )}
            </Button>
          );
        })}
      </div>
      {!available.length && (
        <p role="status">No matching heroes. Try a different name.</p>
      )}
    </main>
  );
}
