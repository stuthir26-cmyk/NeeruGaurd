import { describe, expect, it } from "vitest";
import type { Contact } from "../api/neeruguard";
import { contactFor, isIndianMobile, smsLink } from "./contacts";

const person = (name: string, issue_types: Contact["issue_types"]): Contact => ({
  id: name, building_id: "b", name, role: "Plumber", phone: "+919000000001", channel: "sms", issue_types, created_at: "",
});

describe("contacts", () => {
  it("picks the person registered for the fault", () => {
    const list = [person("Cleaner", ["filter_cleaning"]), person("Plumber", ["no_water", "leak"])];
    expect(contactFor(list, "leak")?.name).toBe("Plumber");
    expect(contactFor(list, "other")).toBeNull();
  });

  it("accepts the usual ways to write an Indian mobile number", () => {
    for (const ok of ["9000000001", "09000000001", "+91 90000 00001", "91-9000000001"]) expect(isIndianMobile(ok), ok).toBe(true);
    for (const bad of ["12345", "5000000001", "+1 415 555 0100", "90000000012"]) expect(isIndianMobile(bad), bad).toBe(false);
  });

  it("escapes the message in the SMS link", () => {
    expect(smsLink("+919000000001", "Leak & no water?")).toBe("sms:+919000000001?body=Leak%20%26%20no%20water%3F");
  });
});
