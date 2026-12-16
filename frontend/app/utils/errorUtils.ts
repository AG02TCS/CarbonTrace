/**
 * Friendly field name dictionary to convert technical schema identifiers
 * into natural, plain-English labels.
 */
const FIELD_LABELS: Record<string, string> = {
  name: "Full Name",
  email: "Email Address",
  password: "Password",
  organization_name: "Organization / Company Name",
  org_name: "Organization / Company Name",
  org_id: "Organization ID",
  role: "User Role",
  secret_key: "Admin Secret Key",
  package_name: "Compliance Package Name",
  supplier_name: "Supplier / Mill Name",
  cn_code: "CN / HS Customs Code",
  comments: "Review Comments",
  action: "Review Action",
  new_role: "New Role",
  user_id: "User Identifier",
  query: "Search Query",
};

/**
 * Humanizes technical Pydantic error entries into clear root causes and instructions.
 */
function humanizePydanticError(err: any): string {
  if (typeof err === "string") return err;
  if (!err || typeof err !== "object") return "Invalid input";

  const loc = Array.isArray(err.loc)
    ? err.loc.filter((part: any) => part !== "body" && part !== "query" && part !== "path").join(".")
    : "";
  
  const fieldName = FIELD_LABELS[loc.toLowerCase()] || (loc ? loc.charAt(0).toUpperCase() + loc.slice(1) : "Field");
  const errType: string = err.type || "";
  const ctx = err.ctx || {};

  // Password-specific clarifications
  if (loc.toLowerCase().includes("password")) {
    if (errType.includes("too_short") || (ctx.min_length && ctx.min_length > 1)) {
      const min = ctx.min_length || 6;
      return `Password is too short: Minimum ${min} characters required for security.`;
    }
    if (errType.includes("too_long") || ctx.max_length) {
      return `Password exceeds the maximum allowed length of ${ctx.max_length} characters.`;
    }
  }

  // Email-specific clarifications
  if (loc.toLowerCase().includes("email")) {
    if (errType.includes("email") || errType.includes("value_error") || errType.includes("pattern")) {
      return `Email Address format is invalid. Please enter a valid work email (e.g. name@company.com).`;
    }
  }

  // Required / missing fields
  if (errType.includes("missing") || errType.includes("none_not_allowed")) {
    return `${fieldName} is required and cannot be left empty.`;
  }

  // Length constraints
  if (errType.includes("too_short") && ctx.min_length) {
    return `${fieldName} must be at least ${ctx.min_length} characters long.`;
  }
  if (errType.includes("too_long") && ctx.max_length) {
    return `${fieldName} must not exceed ${ctx.max_length} characters.`;
  }

  // Numeric bounds
  if (errType.includes("greater_than_equal") && ctx.ge !== undefined) {
    return `${fieldName} must be at least ${ctx.ge}.`;
  }
  if (errType.includes("less_than_equal") && ctx.le !== undefined) {
    return `${fieldName} must be at most ${ctx.le}.`;
  }

  // Default fallback with clean message
  const rawMsg: string = err.msg || err.message || "Invalid input";
  // Remove "Value error, " prefix if present
  const cleanMsg = rawMsg.replace(/^Value error,\s*/i, "").replace(/^String should\s*/i, "Must ");
  return loc ? `${fieldName}: ${cleanMsg}` : cleanMsg;
}

/**
 * Universal error parser to turn API responses and exceptions into clear, actionable root cause messages.
 */
export function parseApiError(errorData: any, fallback: string = "An unexpected error occurred. Please try again."): string {
  if (!errorData) return fallback;

  // Handle Javascript Error instances
  if (errorData instanceof Error) {
    return errorData.message || fallback;
  }

  // Handle simple strings
  if (typeof errorData === "string") {
    return errorData.trim() || fallback;
  }

  // Handle FastAPI detail field
  if (errorData.detail !== undefined && errorData.detail !== null) {
    // Detail as a string
    if (typeof errorData.detail === "string") {
      return errorData.detail;
    }

    // Detail as an array of Pydantic validation errors (FastAPI 422)
    if (Array.isArray(errorData.detail)) {
      const messages = errorData.detail
        .map((item: any) => humanizePydanticError(item))
        .filter(Boolean);

      if (messages.length > 0) {
        return messages.join(" • ");
      }
    }

    // Detail as an object
    if (typeof errorData.detail === "object") {
      return humanizePydanticError(errorData.detail);
    }
  }

  // Handle standard { message: "..." } or { error: "..." }
  if (typeof errorData.message === "string" && errorData.message.trim()) {
    return errorData.message;
  }
  if (typeof errorData.error === "string" && errorData.error.trim()) {
    return errorData.error;
  }

  return fallback;
}
