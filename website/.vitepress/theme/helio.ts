// Helio, the app on the screens of the home page: the energy of a solar house.
// One state for the three screens, like one house seen from three devices.
import { computed, reactive } from "vue";

export const sun = (h: number) => (h > 5.3 && h < 19.7 ? Math.sin(((h - 5.3) / 14.4) * Math.PI) ** 1.35 * 5.4 : 0);
const habits = (h: number) =>
  0.45 + 1.1 * Math.exp(-(((h - 7.4) / 1.2) ** 2)) + 1.9 * Math.exp(-(((h - 19.2) / 1.8) ** 2)) + 0.18 * Math.sin(h * 1.9);

export const house = reactive({
  hour: 13.4, // a minute here is a second for the visitor
  battery: 71,
  devices: [
    { name: "Car charger", place: "Garage", power: 2.1, on: true, icon: "M5 17V6a2 2 0 0 1 2-2h5a2 2 0 0 1 2 2v11M3 20h13M14 10h2a2 2 0 0 1 2 2v3a1.5 1.5 0 0 0 3 0V9l-3-3M9.5 7L8 11h3l-1.5 4" },
    { name: "Heat pump", place: "Whole house", power: 0.9, on: true, icon: "M12 3v18M3 12h18M5.6 5.6l12.8 12.8M18.4 5.6L5.6 18.4" },
    { name: "Pool", place: "Garden", power: 0.7, on: false, icon: "M2 17c2.5 0 2.5 1.5 5 1.5s2.5-1.5 5-1.5 2.5 1.5 5 1.5 2.5-1.5 5-1.5M8 15V6a2 2 0 0 1 4 0M16 15V6a2 2 0 0 1 4 0M8 10h8" },
    { name: "Washer", place: "Laundry", power: 1.2, on: false, icon: "M5 3h14v18H5zM12 9a4 4 0 1 0 0 8 4 4 0 0 0 0-8M8 6h.01" },
  ],
  settings: [
    { name: "Charge the car with the sun only", on: true },
    { name: "Tell me when the battery is full", on: true },
    { name: "Sell what is left", on: true },
  ],
});

export const used = computed(() => house.devices.reduce((sum, d) => sum + (d.on ? d.power : 0), 0));
/** What the house takes at an hour: the devices work with the sun. */
export const load = (h: number) => habits(h) + used.value * (0.12 + 0.55 * Math.exp(-(((h - 13) / 3.4) ** 4)));
export const now = computed(() => {
  const roof = sun(house.hour);
  const home = load(house.hour);
  return { roof, home, extra: roof - home };
});
export const clock = computed(() => {
  const m = Math.floor(house.hour * 60 + 1e-6);
  return `${String(Math.floor(m / 60) % 24).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
});
export const WEEK = [
  { day: "Mon", sun: 24, home: 15 }, { day: "Tue", sun: 30, home: 18 }, { day: "Wed", sun: 17, home: 20 },
  { day: "Thu", sun: 33, home: 16 }, { day: "Fri", sun: 27, home: 21 }, { day: "Sat", sun: 34, home: 23 }, { day: "Sun", sun: 21, home: 14 },
];

export function minute() {
  house.hour = house.hour >= 21 ? 6.5 : house.hour + 1 / 60;
  house.battery = Math.min(100, Math.max(12, house.battery + now.value.extra * 0.09));
}
