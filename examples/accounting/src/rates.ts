// Exchange rates for the invoice screens: the rate table is the default, typing overrides it.
import { useEffect, useState, type Dispatch, type SetStateAction } from "react";
import { api, bookCurrency, type ExchangeRate } from "./api";
import { useLoad } from "./ui";

/** The rate of `currency` on or before `day` (book units per unit), or null. The list is newest first. */
export function tableRate(rates: ExchangeRate[] | null | undefined, currency: string, day: string): number | null {
  const hit = rates?.find((r) => r.currency === currency && r.day <= day);
  return hit ? hit.rate : null;
}

/** A rate as typed in a French field: 0,92 or 4500. */
export const formatRate = (rate: number) => String(Number(rate.toFixed(6))).replace(".", ",");

/**
 * Fills the rate from the rate table when the currency or the date changes, unless the user typed
 * a rate. Returns whether the current rate came from the table, and a way to mark a typed rate.
 */
export function useTableRate(
  currency: string, day: string, setRateText: Dispatch<SetStateAction<string>>,
): { fromTable: boolean; typed: () => void; reset: () => void } {
  const rates = useLoad(() => api.rates(), []);
  const [typed, setTyped] = useState(false);
  const [fromTable, setFromTable] = useState(false);
  useEffect(() => {
    if (typed || currency === bookCurrency()) {
      setFromTable(false);
      return;
    }
    const rate = tableRate(rates.data, currency, day);
    if (rate !== null) {
      setRateText(formatRate(rate));
      setFromTable(true);
    } else {
      setFromTable(false);
    }
  }, [currency, day, rates.data, typed, setRateText]);
  return {
    fromTable,
    typed: () => setTyped(true),
    reset: () => setTyped(false),
  };
}
