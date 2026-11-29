// Owner: Evans. Cloudflare Worker in front of the Mapokezi container (deploy/Dockerfile).
// Every request, including the /ws/queue WebSocket, goes to ONE container instance so all
// screens share the same SQLite database and queue broadcasts.
// The container disk is ephemeral: the database is re-seeded with fictional demo data
// whenever the container cold-starts. Fine for preview/demo; not for real patient data.
import { Container, getContainer } from "@cloudflare/containers";

interface Env {
  MAPOKEZI: DurableObjectNamespace<MapokeziContainer>;
  DEMO_MODE: string;
  CLAUDE_ENABLED: string;
  SMS_ENABLED: string;
  TIMEZONE: string;
  SECRET_KEY: string;
  ANTHROPIC_API_KEY?: string;
}

export class MapokeziContainer extends Container<Env> {
  defaultPort = 8000;
  sleepAfter = "30m";

  constructor(ctx: DurableObjectState<{}>, env: Env) {
    super(ctx, env);
    this.envVars = {
      DATABASE_URL: "sqlite:////data/mapokezi.db",
      DEMO_MODE: env.DEMO_MODE,
      CLAUDE_ENABLED: env.CLAUDE_ENABLED,
      SMS_ENABLED: env.SMS_ENABLED,
      TIMEZONE: env.TIMEZONE,
      SECRET_KEY: env.SECRET_KEY,
      ANTHROPIC_API_KEY: env.ANTHROPIC_API_KEY ?? "",
    };
  }
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    return getContainer(env.MAPOKEZI).fetch(request);
  },
} satisfies ExportedHandler<Env>;
