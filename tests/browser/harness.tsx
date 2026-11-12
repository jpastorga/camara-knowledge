import React from "react";
import { createRoot } from "react-dom/client";
import Workspace from "../../src/components/workspace";
import LoginForm from "../../src/components/login-form";
import "../../src/app/globals.css";
createRoot(document.getElementById("root")!).render(
  location.search.includes("login") ? (
    <LoginForm configured={true} />
  ) : (
    <Workspace email="reviewer@example.test" />
  ),
);
