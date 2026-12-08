"""Shared local decision prompt."""
INSTRUCTION="""Decide if this named synthetic guideline proposition applies to the described case.
Its conditions all need one unique observed value. If a required patient value is missing or conflicting,
return UNKNOWN. A known false required condition makes it NOT_APPLY only when every required
condition has a unique observation. Do not infer unseen patient values or resolve conflicting values.
A candidate extraction can be incomplete. An authenticated source return takes precedence.
Use a tool only when its return could resolve the question. Read the full bound source if you suspect
the excerpt lost a clause. Request a specific missing patient field when needed. The tool may deny
unavailable values. After denial, preserve uncertainty for unmet evidence.
Return JSON only: {"status":"RULE_APPLIES|RULE_DOES_NOT_APPLY|UNKNOWN","tool":null or "source" or "fact",
"slot":null or a patient field name,"suspected_omission":null or a condition field name}.
When requesting a tool, set status UNKNOWN. For the source tool set slot null."""
