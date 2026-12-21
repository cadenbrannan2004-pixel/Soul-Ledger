import { Button } from "@base-ui/react/button";
import { Collapsible } from "@base-ui/react/collapsible";
import { useState } from "react";
import { useBuilds, useBuyPlan } from "./api";
import { BuildId } from "./BuildId";
import { Art, cost } from "./art";
import type { Draft, Hero } from "./model";
import type { components } from "./schema";

type Schema = components["schemas"];
const labels: Record<string, string> = {
  Control: "Crowd control",
  Gun: "Bullet damage",
  Spirit: "Spirit damage",
  Melee: "Melee damage",
  Mobile: "Mobility",
  Tank: "High health",
};
const needLabel = (need: string) => labels[need] ?? need;
const activation = {
  active: "Activate",
  passive: "Triggered",
  innate: "Always on",
};

function Feedback({
  data,
  error,
  retry,
  loading,
}: {
  data?: Schema["BuyPlan"] | Schema["BuildRanking"];
  error?: string;
  retry: () => void;
  loading: string;
}) {
  const retryable =
    error ||
    data?.status === "insufficient_evidence" ||
    data?.status === "unavailable" ||
    !!data?.warnings.length;
  return (
    <>
      <p role="status">{data?.summary ?? error ?? loading}</p>
      {data?.warnings.map((warning, i) => (
        <p key={i} className="warning">
          {warning}
        </p>
      ))}
      {retryable && <Button onClick={retry}>Retry</Button>}
    </>
  );
}

function Purchase({ entry }: { entry: Schema["Purchase"] }) {
  const {
    item,
    timing,
    needs,
    effects,
    tag,
    mode,
    components,
    buy_separately,
  } = entry;
  const modes = new Set([mode, ...effects.map((e) => e.mode)]);
  return (
    <article>
      <div className="detail">
        <Art asset={item} />
        <div>
          <small>
            {timing} · {needs.map(needLabel).join(" + ")}
          </small>
          <h3>{item.name}</h3>
          <p>
            Tier {item.tier} · {item.slot} · {cost(item)} souls
          </p>
        </div>
      </div>
      <p className="advice">{entry.reason}</p>
      {Array.from(modes, (m) => {
        const tags = new Set(
          effects.filter((e) => e.mode === m).map((e) => e.tag),
        );
        if (m === mode && tag) tags.add(tag);
        return (
          <p key={m}>
            <b>{activation[m]}</b> {Array.from(tags).join(" · ")}
          </p>
        );
      })}
      {buy_separately ? (
        <p>Buy separately at full price. Another upgrade uses the component.</p>
      ) : (
        components.length > 0 && (
          <p>Builds from {components.map((c) => c.name).join(" + ")}</p>
        )
      )}
    </article>
  );
}

export function BuyPlan({ draft, heroes }: { draft: Draft; heroes: Hero[] }) {
  const request = useBuyPlan(draft);
  const skipped = request.data?.skipped ?? [];
  function explain(s: Schema["SkippedNeed"]) {
    const names = s.enemy_ids
      .map((id) => heroes.find((h) => h.id === id)?.name ?? `Hero ${id}`)
      .join(", ");
    const why =
      s.reason === "plan_full"
        ? "Other purchases take priority."
        : s.reason === "no_supported_item"
          ? "No reliable counter item found."
          : "This threat alone doesn’t call for a special purchase.";
    return (
      <p key={s.need}>
        <b>
          {needLabel(s.need)} from {names}
        </b>{" "}
        · {why}
      </p>
    );
  }
  const minor = skipped.filter((s) => s.reason === "below_threshold");
  return (
    <section className="panel recommendations">
      <h2>Buy plan</h2>
      <Feedback {...request} loading="Checking counter items…" />
      {request.data?.purchases.map((entry) => (
        <Purchase key={entry.item.id} entry={entry} />
      ))}
      {skipped.filter((s) => s.reason !== "below_threshold").map(explain)}
      {minor.length > 0 && (
        <Collapsible.Root>
          <Collapsible.Trigger>Other threats considered</Collapsible.Trigger>
          <Collapsible.Panel>{minor.map(explain)}</Collapsible.Panel>
        </Collapsible.Root>
      )}
    </section>
  );
}

function Build({
  build,
  old,
  fit,
}: {
  build: Schema["RankedBuild"];
  old: boolean;
  fit: boolean;
}) {
  const { ability_order, item_path } = build;
  return (
    <article>
      <h3>{build.name}</h3>
      <BuildId id={build.build_id} />
      <p>
        {build.proven && <b className="up">Proven · </b>}
        {(100 * build.win_rate).toFixed(1)}% wins ·{" "}
        {build.matches.toLocaleString("en-US")} games ·{" "}
        {build.players.toLocaleString("en-US")} players
      </p>
      {old && <span className="tag">Old</span>}
      {build.outdated.map((note) => (
        <p key={note}>{note}</p>
      ))}
      {fit && (
        <div className="fit">
          <small>Enemy fit</small>
          {build.fit.length === 0 && <p>No matchup notes available.</p>}
          {build.fit.map((note) => (
            <p key={note.need}>
              <b>{needLabel(note.need)}</b>
              {/* Keep the API’s target and upgrade notes, omit numeric cutoffs. */}
              {note.text
                .slice(note.need.length)
                .replace(/ \(looked for .*?\)\.$/, ".")}
            </p>
          ))}
          {build.fit.some((n) => n.unanswered.length > 0) && (
            <p>
              No confirmed answer means we couldn’t verify one. The build may
              still have one.
            </p>
          )}
        </div>
      )}
      <Collapsible.Root>
        <Collapsible.Trigger>Ability order &amp; item path</Collapsible.Trigger>
        <Collapsible.Panel>
          <small>Ability order</small>
          <p>
            {ability_order
              .map((a) =>
                a.unlock ? "Unlock " + a.name : a.name + " +" + a.cost + " AP",
              )
              .join(" → ") || "No ability order listed."}
          </p>
          <small>Item path</small>
          {!item_path.length && <p>No items listed.</p>}
          {item_path.map((section, i) => (
            <p key={i}>
              <b>
                {section.name} {section.optional && "(optional)"}
              </b>{" "}
              {section.items.map((item, j) => (
                <span key={j}>
                  {j > 0 && " → "}
                  {item.name}
                  {!item.available && (
                    <strong className="down"> (unavailable)</strong>
                  )}
                </span>
              ))}
            </p>
          ))}
        </Collapsible.Panel>
      </Collapsible.Root>
    </article>
  );
}

export function CommunityBuilds({
  heroId,
  enemies,
}: {
  heroId: number;
  enemies?: number[];
}) {
  const [fit, setFit] = useState(false);
  const request = useBuilds(heroId, fit ? enemies : undefined);
  const ranking = request.data;
  return (
    <section className="panel recommendations">
      <h2>Community builds</h2>
      <p>Ranked by win rate and player count.</p>
      {enemies && (
        <Button aria-pressed={fit} onClick={() => setFit(!fit)}>
          {fit ? "Hide enemy fit" : "Check enemy fit"}
        </Button>
      )}
      <Feedback
        {...request}
        loading={
          fit
            ? "Checking enemy fit…"
            : "Loading builds… This can take a few seconds."
        }
      />
      {ranking && ranking.builds.length > 0 && (
        <>
          <p>{ranking.caveat}</p>
          {ranking.builds.map((build) => (
            <Build
              key={build.build_id}
              build={build}
              old={build.last_updated < ranking.major_patch}
              fit={fit}
            />
          ))}
        </>
      )}
    </section>
  );
}
