export function resolveScopes(manifest, name, requested, strict = false) {
  if (strict && name !== "all" && name !== "--enabled") {
    throw new Error("Strict release requires all journeys")
  }
  const {enabled_features: features, scopes, full_ready: ready} = manifest
  if (!Array.isArray(features) || !features.length || new Set(features).size !== features.length ||
      !features.every(key=>Object.hasOwn(scopes,key) && /^(full|wp(0[1-9]|1[0-2])-[a-z0-9-]+)$/.test(scopes[key]))) {
    throw new Error("Invalid feature manifest")
  }
  if ((strict || name === "all") && (ready !== true || features.length !== 8 || features.some(key=>scopes[key]!=="full"))) {
    throw new Error("Full verification requires eight complete journeys")
  }
  const keys = name === "all" || name === "--enabled" ? features : [name]
  return keys.map(key=>{
    if (!features.includes(key) || (requested !== undefined && scopes[key] !== requested)) {
      throw new Error("Feature or scope is unavailable")
    }
    return [key,scopes[key]]
  })
}
