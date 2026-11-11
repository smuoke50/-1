import { createAuthClient } from "better-auth/react";

// No baseURL needed: the auth server runs on the same domain as the app.
export const authClient = createAuthClient();

export const { signIn, signUp, signOut, useSession } = authClient;
