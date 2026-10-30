{
    "feature_flags": std.parseYaml(importstr "../config/feature_flags.yaml"),
} + std.parseYaml(importstr "../constants/main.yaml")
