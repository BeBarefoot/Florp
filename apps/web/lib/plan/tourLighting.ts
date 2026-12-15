// Artistic presets in plan space, independent of address and compass bearing.
export const tourLighting = {
  daylight: {
    label: "Daylight", description: "Soft daylight with a neutral sky",
    sky: "#d4e3e9", fill: "#fff6ea", bounce: "#b4b3aa", ambient: 1.45,
    sun: "#fff0d6", intensity: 2, direction: null,
  },
  morning: {
    label: "Morning", description: "Warm morning light from the left side of the floor plan",
    sky: "#fae5cf", fill: "#fff4e6", bounce: "#c2afa0", ambient: 1.36,
    sun: "#ffce96", intensity: 2.45, direction: [-1.2, .9, -.45],
  },
  golden: {
    label: "Golden hour", description: "Low amber sunlight from the right side of the floor plan with long shadows",
    sky: "#ffd4ad", fill: "#ffe1cc", bounce: "#bfa597", ambient: 1.22,
    sun: "#ffb269", intensity: 2.75, direction: [1.4, .62, -.4],
  },
  overcast: {
    label: "Overcast", description: "Cool diffuse overcast light without direct sunlight",
    sky: "#d9e1e8", fill: "#eef5ff", bounce: "#bfc3c8", ambient: 2.1,
    sun: "#ffffff", intensity: 0, direction: null,
  },
};
export type TourLighting = keyof typeof tourLighting;
