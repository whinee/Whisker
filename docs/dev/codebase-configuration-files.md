# Codebase Configuration Files
## Configuration Files Cascade

Different File extensions have different use cases, and is done so for practicality and ease of remembering their purposes. The graph below shows the dependence of one file extension to another, whereas the dependent points to the dependencies (done so as mermaid.js does not have the capability to point continuously upwards when the direction of the graph is top to bottom).


```mermaid
---
config:
  look: handDrawn
  theme: light
---

graph TD
    H ~~~ G
    H[**App** Constants<br>./src/values/constants.yaml] --> |read| G
    H ~~~ G
    H ~~~ G
    H ~~~ G
    D ~~~ G


    F[**Dev Tools** Constants<br>./dev/values/constants/*.yaml] --> |read| A[**Dev Tools**]

    F --> |import| B & C
    A --> |external variables| B[Dependencies<br>.libsonnet] -->
	|import| C[Dependents/<br>Config Templates<br>.jsonnet] --> |read| A

    A ----> |write| D[Output for **App**<br>./src/values/variables.json] 
    D --> |read| G[**App**]

    E[Programmatic<br>Variables<br>.dev.json] --> |read| A
    A --> |write| E[Programmatic<br>Variables<br>.dev.json] ~~~~~ G

    A ----> |write| I[Outputs for **Other Tools**<br>./dev/values/outputs/*.json] --> |read| J[**Other Tools**]

    subgraph Dev Tools
    F;A;B;C;E
    end

    subgraph Other Tools
    I;J
    end

    subgraph App
    D;G;H
    end
```

**Dev Tools** write to and consume the files within the config cascade group.

Below is a table outlining the capabilities and what a configuration file should and should not be able to do or be.

| Emojis |                    Meaning                     |
| :----: | :--------------------------------------------: |
|   ✅    | Yes; Absolute requirement of the specification |
|   🟥   | No; Absolute prohibition of the specification  |
|   🟨   |                  May; Can be                   |

|              Parameters               |        Configuration files with this file extension...         |
| :-----------------------------------: | :------------------------------------------------------------: |
|              Standalone               |       ...does not depend on other configuration file/s.        |
|   Configuration File<br>Dependency    |        ...is depended on by other configuration file/s.        |
|    Configuration File<br>Dependent    |           ...depends on other configuration file/s.            |
| Programmatically<br>In-place Editable | ...can be edited programmatically in-place with **Dev Tools**. |
|            Program Output             |               ...is an output of **Dev Tools**.                |
|            Human Editable             |                 ...can be modified by a human.                 |

| File Extension | Standalone | Configuration File<br>Dependency | Configuration File<br>Dependent | Programmatically<br>Editable In-place | Program Output | Human Editable |     Scope     |
| :------------: | :--------: | :------------------------------: | :-----------------------------: | :-----------------------------------: | :------------: | :------------: | :-----------: |
|    `.yaml`     |     ✅      |                🟥                |               🟥                |                  🟥                   |       🟥       |       ✅        |      App      |
|  `.libsonnet`  |     🟨     |                ✅                 |               🟨                |                  🟥                   |       🟥       |       ✅        | **Dev Tools** |
|   `.jsonnet`   |     🟨     |                🟥                |               🟨                |                  🟥                   |       🟥       |       ✅        | **Dev Tools** |
|  `.dev.json`   |     ✅      |                🟥                |               🟥                |                   ✅                   |       🟥       |       🟥       | **Dev Tools** |
|    `.json`     |     ✅      |                🟥                |               🟥                |                  🟥                   |       ✅        |       🟥       |      App      |

Every file extension is considered a file mostly containing constant values (except for jsonnet files that are dependent to another `.libsonnet` configuration file). It is well understood that every file extension above should be human readable, but that does not mean that it should be editable by a human.

| File Extension |                                                                Configuration files with this file extension...                                                                |
| :------------: | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------------: |
|    `.yaml`     |                                    Are human editable files that contain constant values to be consumed by the **Dev Tools** and the App.                                     |
|  `.libsonnet`  |                                                  Are a subset of Jsonnet files that are dependencies of other Jsonnet files.                                                  |
|   `.jsonnet`   | Are a superset (extension) of JSON, which introduces variables, imports, and many more.<br>Used for configuration that requires importing variables from a `.libsonnet` file. |
|  `.dev.json`   |                             Are a subset of JSON files that can be programmatically edited in-place with the **Dev Tools** and be consumed by it.                             |
|    `.json`     |                                                 Are an output of **Dev Tools** to be consumed by the **App** or other tools.                                                  |

Below are locations which these configuration files with specific file extensions can be seen, depending on their uses,

| File Extension |                                                           Location                                                           |
| :------------: | :--------------------------------------------------------------------------------------------------------------------------: |
|    `.yaml`     |                 **Dev Tools**: `./dev/values/constants/main.yaml`<br>**App**: `./src/values/constants.yaml`                  |
|  `.libsonnet`  |                                                 `./dev/values/dependencies/`                                                 |
|   `.jsonnet`   |                    Dependents: `./dev/values/dependents/`<br>Config Templates: `./dev/templates/config/`                     |
|  `.dev.json`   |                                            `./dev/values/programmatic_variables`                                             |
|  <br>`.json`   | **App**: `./src/values/variables.json`<br>Config Templates: `./dev/templates/config/`<br>Other Tools: `./dev/values/outputs` |

## Relational Graph

```mermaid
---
config:
  look: handDrawn
---

graph TD
    L["dev/templates/config/app_config_template.json"] -.->
    |template thru<br>dev tools<br>gen_conf| K

    K["src/values/config_template.json"] & J[src/values/variables.json] & I[src/values/constants.yaml] & O -->
    |read| C[**App**]
    
    Q[/user/] --> |invoked| P["**justfile**"] -->
    |conditions / args| A[**Dev Tools**<br>gen_conf] -->
    |write| O["src/values/conditionals.json"]

    Q --> |invoked w/<br>conditions / args| A -->
    |write| G[dev/values/programmatic_variables/main.dev.json] --->
    |import| H[dev/templates/config/app_variables.jsonnet] -.->
    |template thru<br>dev tools<br>gen_conf| J

    G --> |read| N[**Dev Tools**<br>Other tools] & B[**Other Tools**]

    D[dev/values/constants/main.yaml] & M["dev/values/config/feature_flags.yaml"] -->
    |import| E[dev/values/dependencies/main.libsonnet] -->
    |import| F[dev/values/dependents/build.jsonnet]
    
    D ---> |import| H
```

## Explanation for Each Files

### `src/values/conditionals.json`

Named so as it houses conditional constants. As in, It can change depending on which OS you are running the app, or whether you are in the dev environment or building the app for production.
## Ramblings

Should I make a `.yaml` to `.imd.json` (intermediate JSON file) for a `.libsonnet` or `.jsonnet` to import?  This is because, according to the [Jsonnet Documentation](https://jsonnet.org/ref/stdlib.html#std-parseYaml), `std.parseYaml` does not support YAML documents with scalar values at the root.