import type { components } from "./schema";

export type Hero = components["schemas"]["Hero"];
export type Draft = components["schemas"]["MatchupRequest"];
export type Prediction = components["schemas"]["MatchupResponse"];

export const sideNames = { Team0: "Hidden King", Team1: "Archmother" };

export interface Item {
  id: number;
  name: string;
  slot: string;
  cost: number;
  tier: number;
  image_url: string | null;
}
export interface Player {
  hero: Hero;
  cs: number;
  denies: number;
  souls: number;
  kda: string;
  items: Item[];
}
export interface Match {
  id: string | null;
  roster: Hero[];
  you: number;
  seconds: number;
  delay: number;
  players: Player[];
  walkers: [number, number];
  forecast: { series: number[]; factors: string[] };
  threats: { hero: Hero; reason: string; spike?: string }[];
  purchases: { item: Item; kind: string; reason: string; gain: number }[];
  builds: {
    id: number;
    name: string;
    fit: number;
    reason: string;
    order: string;
    path: Item[];
  }[];
}
