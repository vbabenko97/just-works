// JSON text stays literal unless the action explicitly opts into substitution.
module.exports = function inputText(action, env) {
  if (action.expandEnv !== true) return action.text;
  return action.text.replace(/\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)/g, (_, braced, bare) => {
    const name = braced || bare;
    if (!Object.hasOwn(env, name)) throw new Error(`environment variable ${name} is not set`);
    return env[name];
  });
};
