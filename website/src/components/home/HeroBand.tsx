"use client";

import { GuillocheBand } from "@/components/fragments/GuillocheBand";
import type { DayData } from "@/lib/guilloche";

/**
 * GuillocheBand behind a client boundary: server HTML still contains the band, but the RSC payload
 * carries only its props instead of a second copy of the path data.
 */
export function HeroBand(props: { day: DayData; width?: number; height?: number; className?: string }) {
  return <GuillocheBand {...props} />;
}
