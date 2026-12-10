import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Health Worker Voice Decision Support",
    short_name: "HealthVoice",
    description:
      "Voice-enabled clinical guideline decision support with strict citations and red-flag escalation.",
    start_url: "/",
    display: "standalone",
    background_color: "#f8fafc",
    theme_color: "#0f766e",
  };
}
