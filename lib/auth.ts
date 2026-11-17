import { betterAuth } from "better-auth";
import { nextCookies } from "better-auth/next-js";
import Database from "better-sqlite3";

// Reads BETTER_AUTH_SECRET and BETTER_AUTH_URL from the environment (.env).
export const auth = betterAuth({
  database: new Database(process.env.DATABASE_PATH ?? "./sqlite.db"),
  emailAndPassword: {
    enabled: true,
  },
  // Lets server actions that call auth.api.* set cookies. Keep it last.
  plugins: [nextCookies()],
});
