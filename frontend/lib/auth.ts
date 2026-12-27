import { betterAuth, type BetterAuthOptions } from "better-auth";
import { nextCookies } from "better-auth/next-js";
import { anonymous, jwt } from "better-auth/plugins";
import { PostgresDialect } from "kysely";
import { Pool } from "pg";

function required(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`${name} is not set. See .env.example.`);
  return value;
}

/** With Google, people prove that an address is theirs, and there are no passwords to lose. */
export const usesGoogle = () =>
  Boolean(process.env.GOOGLE_CLIENT_ID && process.env.GOOGLE_CLIENT_SECRET);

function options() {
  const secret = required("BETTER_AUTH_SECRET");
  if (secret.length < 32) throw new Error("BETTER_AUTH_SECRET must have at least 32 characters.");
  // The Python side writes the driver's name into the address; this library does not want it.
  const connectionString = required("DATABASE_URL").replace("postgresql+psycopg:", "postgresql:");
  return {
    baseURL: required("BETTER_AUTH_URL"),
    secret,
    telemetry: { enabled: false },
    database: {
      dialect: new PostgresDialect({ pool: new Pool({ connectionString, max: 5 }) }),
      type: "postgres",
      // Passwords and sessions stay apart from the tables that the API uses.
      schemaName: "auth",
    },
    advanced: { database: { generateId: "uuid" } },
    emailAndPassword: { enabled: !usesGoogle(), minPasswordLength: 10 },
    socialProviders: usesGoogle()
      ? {
          google: {
            clientId: required("GOOGLE_CLIENT_ID"),
            clientSecret: required("GOOGLE_CLIENT_SECRET"),
            prompt: "select_account" as const,
          },
        }
      : {},
    // Never join a Google account to an older password account with the same address: someone
    // else may have made that one, because addresses were not checked.
    account: { accountLinking: { enabled: false } },
    // Slows down password guessing. Kept in the database so that a restart does not reset it.
    rateLimit: {
      enabled: true,
      storage: "database",
      customRules: {
        "/sign-in/email": { window: 60, max: 10 },
        "/sign-up/email": { window: 3600, max: 10 },
        "/sign-in/anonymous": { window: 3600, max: 10 },
      },
    },
    plugins: [
      anonymous(),
      jwt({
        jwt: {
          issuer: "rag-assistant-web",
          audience: "rag-assistant-api",
          expirationTime: "5m",
          definePayload: ({ user }) => ({ email: user.email, guest: user.isAnonymous === true }),
        },
      }),
      nextCookies(),
    ],
  } satisfies BetterAuthOptions;
}

const create = () => betterAuth(options());
let instance: ReturnType<typeof create> | undefined;

/** Created on first use, because the build runs without any secrets. */
export const auth = () => (instance ??= create());
