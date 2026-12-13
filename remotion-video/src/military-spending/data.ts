export interface CountryTotalRow {
  iso: string;
  nameZh: string;
  nameEn: string;
  spendBillion: number; // USD Billions
  worldSharePct: number;
  gdpPct: number;
  perCapitaUsd: number;
  highlight?: "orange" | "blue" | "crimson" | "neutral";
  note?: string;
}

export const GLOBAL_STATS = {
  totalTrillion: 2.887,
  consecutiveGrowthYears: 11,
  globalGdpPct: 2.5,
  top5Trillion: 1.686,
  top5SharePct: 58,
  nato32Trillion: 1.581,
  nato32SharePct: 55,
  countriesTracked: 151,
  noStandingArmyCount: 21,
};

export const TOP_TOTAL_SPENDERS: CountryTotalRow[] = [
  {
    iso: "840",
    nameZh: "美國",
    nameEn: "USA",
    spendBillion: 954.4,
    worldSharePct: 33.1,
    gdpPct: 3.1,
    perCapitaUsd: 2755,
    highlight: "orange",
    note: "一家佔全球近三分之一",
  },
  {
    iso: "156",
    nameZh: "中國",
    nameEn: "China",
    spendBillion: 335.5,
    worldSharePct: 11.6,
    gdpPct: 1.7,
    perCapitaUsd: 238,
    highlight: "blue",
    note: "不到美國的四成",
  },
  {
    iso: "643",
    nameZh: "俄羅斯",
    nameEn: "Russia",
    spendBillion: 168.0,
    worldSharePct: 5.8,
    gdpPct: 7.5,
    perCapitaUsd: 1160,
    highlight: "neutral",
    note: "戰時高比例投入",
  },
  {
    iso: "276",
    nameZh: "德國",
    nameEn: "Germany",
    spendBillion: 116.0,
    worldSharePct: 4.0,
    gdpPct: 2.3,
    perCapitaUsd: 1380,
    highlight: "neutral",
    note: "歐洲軍費第一大國",
  },
  {
    iso: "356",
    nameZh: "印度",
    nameEn: "India",
    spendBillion: 112.1,
    worldSharePct: 3.9,
    gdpPct: 2.3,
    perCapitaUsd: 78,
    highlight: "neutral",
    note: "人口大國、人均偏低",
  },
];

export const GDP_BURDEN_TOP = [
  { iso: "804", nameZh: "烏克蘭", pct: 39.6, color: "crimson" as const, tag: "戰時極限・比第 2 名高 4 倍以上" },
  { iso: "012", nameZh: "阿爾及利亞", pct: 8.8, color: "orange" as const, tag: "第 2 名" },
  { iso: "376", nameZh: "以色列", pct: 7.8, color: "orange" as const, tag: "第 3 名" },
  { iso: "643", nameZh: "俄羅斯", pct: 7.5, color: "orange" as const, tag: "第 4 名" },
  { iso: "840", nameZh: "美國", pct: 3.1, color: "blue" as const, tag: "總額第 1，GDP 佔比僅 3.1%" },
  { iso: "826", nameZh: "英國", pct: 2.4, color: "neutral" as const, tag: "歐洲三大經濟體" },
  { iso: "276", nameZh: "德國", pct: 2.3, color: "neutral" as const, tag: "歐洲三大經濟體" },
  { iso: "250", nameZh: "法國", pct: 2.0, color: "neutral" as const, tag: "歐洲三大經濟體" },
  { iso: "156", nameZh: "中國", pct: 1.7, color: "neutral" as const, tag: "總額第 2，GDP 佔比僅 1.7%" },
];

export const PER_CAPITA_TOP = [
  { rank: 1, iso: "376", nameZh: "以色列", usd: 5108, tag: "全球第 1・高強度區域威脅", accent: "orange" as const },
  { rank: 2, iso: "578", nameZh: "挪威", usd: 3040, tag: "全球第 2・能源富裕高所得", accent: "blue" as const },
  { rank: 3, iso: "702", nameZh: "新加坡", usd: 2980, tag: "全球第 3・領土狹小高度警戒", accent: "cyan" as const },
  { rank: 4, iso: "840", nameZh: "美國", usd: 2755, tag: "退居第 4・總額霸主", accent: "amber" as const },
];

// Deterministic 151-country GDP% distribution array (index 0 = Ukraine 39.6%, 1..150 all < 10%)
export const ALL_151_GDP_PCT: number[] = (() => {
  const arr: number[] = [39.6, 8.8, 7.8, 7.5, 6.8, 6.1, 5.4, 4.9, 4.5, 4.2, 3.9, 3.6, 3.4, 3.2, 3.1];
  // Fill remaining 136 countries smoothly from 3.0% down to 0.25%
  const remaining = 151 - arr.length;
  for (let i = 0; i < remaining; i++) {
    const t = i / (remaining - 1);
    const val = 3.0 * Math.pow(1 - t, 1.45) + 0.25;
    arr.push(Number(val.toFixed(2)));
  }
  return arr;
})();

// 21 sovereign states without standing armies (ISO 3166-1 numeric codes)
export const NO_ARMY_ISO_CODES = new Set<string>([
  "188", // Costa Rica
  "352", // Iceland
  "591", // Panama
  "480", // Mauritius
  "090", // Solomon Islands
  "548", // Vanuatu
  "882", // Samoa
  "308", // Grenada
  "662", // Saint Lucia
  "670", // Saint Vincent
  "212", // Dominica
  "438", // Liechtenstein
  "020", // Andorra
  "492", // Monaco
  "674", // San Marino
  "336", // Vatican City
  "584", // Marshall Islands
  "583", // Micronesia
  "585", // Palau
  "520", // Nauru
  "798", // Tuvalu
  "296", // Kiribati
]);

// Map coloring lookup by ISO numeric code
export const COUNTRY_METRICS: Record<
  string,
  { totalTier: number; gdpPct: number; perCapitaTier: number }
> = {
  "840": { totalTier: 5, gdpPct: 3.1, perCapitaTier: 4 }, // USA
  "156": { totalTier: 4, gdpPct: 1.7, perCapitaTier: 1 }, // China
  "643": { totalTier: 3, gdpPct: 7.5, perCapitaTier: 2 }, // Russia
  "276": { totalTier: 3, gdpPct: 2.3, perCapitaTier: 2 }, // Germany
  "356": { totalTier: 3, gdpPct: 2.3, perCapitaTier: 1 }, // India
  "826": { totalTier: 2, gdpPct: 2.4, perCapitaTier: 2 }, // UK
  "250": { totalTier: 2, gdpPct: 2.0, perCapitaTier: 2 }, // France
  "682": { totalTier: 2, gdpPct: 6.8, perCapitaTier: 3 }, // Saudi Arabia
  "392": { totalTier: 2, gdpPct: 1.6, perCapitaTier: 1 }, // Japan
  "410": { totalTier: 2, gdpPct: 2.8, perCapitaTier: 2 }, // South Korea
  "036": { totalTier: 2, gdpPct: 2.0, perCapitaTier: 2 }, // Australia
  "380": { totalTier: 2, gdpPct: 1.6, perCapitaTier: 1 }, // Italy
  "616": { totalTier: 2, gdpPct: 4.2, perCapitaTier: 2 }, // Poland
  "804": { totalTier: 2, gdpPct: 39.6, perCapitaTier: 3 }, // Ukraine
  "012": { totalTier: 1, gdpPct: 8.8, perCapitaTier: 1 }, // Algeria
  "376": { totalTier: 2, gdpPct: 7.8, perCapitaTier: 5 }, // Israel
  "578": { totalTier: 1, gdpPct: 2.4, perCapitaTier: 4 }, // Norway
  "702": { totalTier: 1, gdpPct: 2.8, perCapitaTier: 4 }, // Singapore
  "124": { totalTier: 1, gdpPct: 1.4, perCapitaTier: 2 }, // Canada
  "076": { totalTier: 1, gdpPct: 1.1, perCapitaTier: 1 }, // Brazil
  "792": { totalTier: 1, gdpPct: 2.1, perCapitaTier: 1 }, // Turkey
  "752": { totalTier: 1, gdpPct: 2.2, perCapitaTier: 2 }, // Sweden
  "246": { totalTier: 1, gdpPct: 2.4, perCapitaTier: 2 }, // Finland
  "528": { totalTier: 1, gdpPct: 2.1, perCapitaTier: 2 }, // Netherlands
  "724": { totalTier: 1, gdpPct: 1.4, perCapitaTier: 1 }, // Spain
  "158": { totalTier: 1, gdpPct: 2.5, perCapitaTier: 2 }, // Taiwan
};
