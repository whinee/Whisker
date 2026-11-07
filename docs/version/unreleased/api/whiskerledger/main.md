<h1 id=""><a href="#">Module whiskerledger.main</a></h1>

[← Go back to `whiskerledger`](./index.md)

<h2 id="functions"><a href="#functions">Functions</a></h2>

<h3 id="functions-create_app"><a href="#functions-create_app"><pre>create_app</pre></a></h3>

```python
(app_settings: Settings | None = None) → fastapi.applications.FastAPI
```

<h3 id="functions-create_memory_proposal"><a href="#functions-create_memory_proposal"><pre>create_memory_proposal</pre></a></h3>

```python
(request: ProposalRequest, services: Services = Depends(dependency=<function get_services>, use_cache=True, scope=None)) → dict[str, typing.Any]
```

<h3 id="functions-get_services"><a href="#functions-get_services"><pre>get_services</pre></a></h3>

```python
(request: Request) → whiskerledger.main.Services
```

<h3 id="functions-healthz"><a href="#functions-healthz"><pre>healthz</pre></a></h3>

```python
() → dict[str, str]
```

<h3 id="functions-index_status"><a href="#functions-index_status"><pre>index_status</pre></a></h3>

```python
(job_id: str) → dict[str, typing.Any]
```

<h3 id="functions-read_document"><a href="#functions-read_document"><pre>read_document</pre></a></h3>

```python
(payload: dict[str, str], services: Services = Depends(dependency=<function get_services>, use_cache=True, scope=None)) → dict[str, typing.Any]
```

<h3 id="functions-readyz"><a href="#functions-readyz"><pre>readyz</pre></a></h3>

```python
(services: Services = Depends(dependency=<function get_services>, use_cache=True, scope=None)) → dict[str, typing.Any]
```

<h3 id="functions-require_api_key"><a href="#functions-require_api_key"><pre>require_api_key</pre></a></h3>

```python
(services: Services = Depends(dependency=<function get_services>, use_cache=True, scope=None), authorization: str | None = Header(None)) → None
```

<h3 id="functions-search"><a href="#functions-search"><pre>search</pre></a></h3>

```python
(request: SearchRequest, services: Services = Depends(dependency=<function get_services>, use_cache=True, scope=None)) → dict[str, typing.Any]
```

<h3 id="functions-start_index"><a href="#functions-start_index"><pre>start_index</pre></a></h3>

```python
(request: IndexRequest, background_tasks: BackgroundTasks, services: Services = Depends(dependency=<function get_services>, use_cache=True, scope=None)) → dict[str, typing.Any]
```

<h3 id="functions-stats"><a href="#functions-stats"><pre>stats</pre></a></h3>

```python
(services: Services = Depends(dependency=<function get_services>, use_cache=True, scope=None)) → dict[str, typing.Any]
```

<h2 id="classes"><a href="#classes">Classes</a></h2>

<h3 id="classes-indexrequest"><a href="#classes-indexrequest"><pre>IndexRequest</pre></a></h3>

```python
(**data: Any)
```

!!! abstract "Usage Documentation"
    [Models](../concepts/models.md)

A base class for creating Pydantic models.

Attributes:
    __class_vars__: The names of the class variables defined on the model.
    __private_attributes__: Metadata about the private attributes of the model.
    __signature__: The synthesized `__init__` [`Signature`][inspect.Signature] of the model.

    __pydantic_complete__: Whether model building is completed, or if there are still undefined fields.
    __pydantic_core_schema__: The core schema of the model.
    __pydantic_custom_init__: Whether the model has a custom `__init__` function.
    __pydantic_decorators__: Metadata containing the decorators defined on the model.
        This replaces `Model.__validators__` and `Model.__root_validators__` from Pydantic V1.
    __pydantic_generic_metadata__: A dictionary containing metadata about generic Pydantic models.
        The `origin` and `args` items map to the [`__origin__`][genericalias.__origin__]
        and [`__args__`][genericalias.__args__] attributes of [generic aliases][types-genericalias],
        and the `parameter` item maps to the `__parameter__` attribute of generic classes.
    __pydantic_parent_namespace__: Parent namespace of the model, used for automatic rebuilding of models.
    __pydantic_post_init__: The name of the post-init method for the model, if defined.
    __pydantic_root_model__: Whether the model is a [`RootModel`][pydantic.root_model.RootModel].
    __pydantic_serializer__: The `pydantic-core` `SchemaSerializer` used to dump instances of the model.
    __pydantic_validator__: The `pydantic-core` `SchemaValidator` used to validate instances of the model.

    __pydantic_fields__: A dictionary of field names and their corresponding [`FieldInfo`][pydantic.fields.FieldInfo] objects.
    __pydantic_computed_fields__: A dictionary of computed field names and their corresponding [`ComputedFieldInfo`][pydantic.fields.ComputedFieldInfo] objects.

    __pydantic_extra__: A dictionary containing extra values, if [`extra`][pydantic.config.ConfigDict.extra]
        is set to `'allow'`.
    __pydantic_fields_set__: The names of fields explicitly set during instantiation.
    __pydantic_private__: Values of private attributes set on the model instance.

Create a new model by parsing and validating input data from keyword arguments.

Raises [`ValidationError`][pydantic_core.ValidationError] if the input data cannot be
validated to form a valid model.

`self` is explicitly positional-only to allow `self` as a field name.

<h4 id="classes-indexrequest-ancestors-in-mro"><a href="#classes-indexrequest-ancestors-in-mro">Ancestors (in MRO)</a></h4>

- pydantic.main.BaseModel

<h4 id="classes-indexrequest-class-variables"><a href="#classes-indexrequest-class-variables">Class variables</a></h4>

<h5 id="classes-indexrequest-class-variables-corpora"><a href="#classes-indexrequest-class-variables-corpora"><pre>corpora</pre></a></h5>

```python
list[typing.Literal['memory', 'jdex']]
```

The type of the None singleton.

<h5 id="classes-indexrequest-class-variables-model_config"><a href="#classes-indexrequest-class-variables-model_config"><pre>model_config</pre></a></h5>

The type of the None singleton.

<h3 id="classes-proposalrequest"><a href="#classes-proposalrequest"><pre>ProposalRequest</pre></a></h3>

```python
(**data: Any)
```

!!! abstract "Usage Documentation"
    [Models](../concepts/models.md)

A base class for creating Pydantic models.

Attributes:
    __class_vars__: The names of the class variables defined on the model.
    __private_attributes__: Metadata about the private attributes of the model.
    __signature__: The synthesized `__init__` [`Signature`][inspect.Signature] of the model.

    __pydantic_complete__: Whether model building is completed, or if there are still undefined fields.
    __pydantic_core_schema__: The core schema of the model.
    __pydantic_custom_init__: Whether the model has a custom `__init__` function.
    __pydantic_decorators__: Metadata containing the decorators defined on the model.
        This replaces `Model.__validators__` and `Model.__root_validators__` from Pydantic V1.
    __pydantic_generic_metadata__: A dictionary containing metadata about generic Pydantic models.
        The `origin` and `args` items map to the [`__origin__`][genericalias.__origin__]
        and [`__args__`][genericalias.__args__] attributes of [generic aliases][types-genericalias],
        and the `parameter` item maps to the `__parameter__` attribute of generic classes.
    __pydantic_parent_namespace__: Parent namespace of the model, used for automatic rebuilding of models.
    __pydantic_post_init__: The name of the post-init method for the model, if defined.
    __pydantic_root_model__: Whether the model is a [`RootModel`][pydantic.root_model.RootModel].
    __pydantic_serializer__: The `pydantic-core` `SchemaSerializer` used to dump instances of the model.
    __pydantic_validator__: The `pydantic-core` `SchemaValidator` used to validate instances of the model.

    __pydantic_fields__: A dictionary of field names and their corresponding [`FieldInfo`][pydantic.fields.FieldInfo] objects.
    __pydantic_computed_fields__: A dictionary of computed field names and their corresponding [`ComputedFieldInfo`][pydantic.fields.ComputedFieldInfo] objects.

    __pydantic_extra__: A dictionary containing extra values, if [`extra`][pydantic.config.ConfigDict.extra]
        is set to `'allow'`.
    __pydantic_fields_set__: The names of fields explicitly set during instantiation.
    __pydantic_private__: Values of private attributes set on the model instance.

Create a new model by parsing and validating input data from keyword arguments.

Raises [`ValidationError`][pydantic_core.ValidationError] if the input data cannot be
validated to form a valid model.

`self` is explicitly positional-only to allow `self` as a field name.

<h4 id="classes-proposalrequest-ancestors-in-mro"><a href="#classes-proposalrequest-ancestors-in-mro">Ancestors (in MRO)</a></h4>

- pydantic.main.BaseModel

<h4 id="classes-proposalrequest-class-variables"><a href="#classes-proposalrequest-class-variables">Class variables</a></h4>

<h5 id="classes-proposalrequest-class-variables-content"><a href="#classes-proposalrequest-class-variables-content"><pre>content</pre></a></h5>

```python
str
```

The type of the None singleton.

<h5 id="classes-proposalrequest-class-variables-model_config"><a href="#classes-proposalrequest-class-variables-model_config"><pre>model_config</pre></a></h5>

The type of the None singleton.

<h5 id="classes-proposalrequest-class-variables-source"><a href="#classes-proposalrequest-class-variables-source"><pre>source</pre></a></h5>

```python
str | None
```

The type of the None singleton.

<h5 id="classes-proposalrequest-class-variables-tags"><a href="#classes-proposalrequest-class-variables-tags"><pre>tags</pre></a></h5>

```python
list[str]
```

The type of the None singleton.

<h5 id="classes-proposalrequest-class-variables-title"><a href="#classes-proposalrequest-class-variables-title"><pre>title</pre></a></h5>

```python
str
```

The type of the None singleton.

<h3 id="classes-searchrequest"><a href="#classes-searchrequest"><pre>SearchRequest</pre></a></h3>

```python
(**data: Any)
```

!!! abstract "Usage Documentation"
    [Models](../concepts/models.md)

A base class for creating Pydantic models.

Attributes:
    __class_vars__: The names of the class variables defined on the model.
    __private_attributes__: Metadata about the private attributes of the model.
    __signature__: The synthesized `__init__` [`Signature`][inspect.Signature] of the model.

    __pydantic_complete__: Whether model building is completed, or if there are still undefined fields.
    __pydantic_core_schema__: The core schema of the model.
    __pydantic_custom_init__: Whether the model has a custom `__init__` function.
    __pydantic_decorators__: Metadata containing the decorators defined on the model.
        This replaces `Model.__validators__` and `Model.__root_validators__` from Pydantic V1.
    __pydantic_generic_metadata__: A dictionary containing metadata about generic Pydantic models.
        The `origin` and `args` items map to the [`__origin__`][genericalias.__origin__]
        and [`__args__`][genericalias.__args__] attributes of [generic aliases][types-genericalias],
        and the `parameter` item maps to the `__parameter__` attribute of generic classes.
    __pydantic_parent_namespace__: Parent namespace of the model, used for automatic rebuilding of models.
    __pydantic_post_init__: The name of the post-init method for the model, if defined.
    __pydantic_root_model__: Whether the model is a [`RootModel`][pydantic.root_model.RootModel].
    __pydantic_serializer__: The `pydantic-core` `SchemaSerializer` used to dump instances of the model.
    __pydantic_validator__: The `pydantic-core` `SchemaValidator` used to validate instances of the model.

    __pydantic_fields__: A dictionary of field names and their corresponding [`FieldInfo`][pydantic.fields.FieldInfo] objects.
    __pydantic_computed_fields__: A dictionary of computed field names and their corresponding [`ComputedFieldInfo`][pydantic.fields.ComputedFieldInfo] objects.

    __pydantic_extra__: A dictionary containing extra values, if [`extra`][pydantic.config.ConfigDict.extra]
        is set to `'allow'`.
    __pydantic_fields_set__: The names of fields explicitly set during instantiation.
    __pydantic_private__: Values of private attributes set on the model instance.

Create a new model by parsing and validating input data from keyword arguments.

Raises [`ValidationError`][pydantic_core.ValidationError] if the input data cannot be
validated to form a valid model.

`self` is explicitly positional-only to allow `self` as a field name.

<h4 id="classes-searchrequest-ancestors-in-mro"><a href="#classes-searchrequest-ancestors-in-mro">Ancestors (in MRO)</a></h4>

- pydantic.main.BaseModel

<h4 id="classes-searchrequest-class-variables"><a href="#classes-searchrequest-class-variables">Class variables</a></h4>

<h5 id="classes-searchrequest-class-variables-corpora"><a href="#classes-searchrequest-class-variables-corpora"><pre>corpora</pre></a></h5>

```python
list[typing.Literal['memory', 'jdex']]
```

The type of the None singleton.

<h5 id="classes-searchrequest-class-variables-limit"><a href="#classes-searchrequest-class-variables-limit"><pre>limit</pre></a></h5>

```python
int
```

The type of the None singleton.

<h5 id="classes-searchrequest-class-variables-model_config"><a href="#classes-searchrequest-class-variables-model_config"><pre>model_config</pre></a></h5>

The type of the None singleton.

<h5 id="classes-searchrequest-class-variables-query"><a href="#classes-searchrequest-class-variables-query"><pre>query</pre></a></h5>

```python
str
```

The type of the None singleton.

<h3 id="classes-services"><a href="#classes-services"><pre>Services</pre></a></h3>

```python
(settings: Settings)
```

---

[← Go back to `whiskerledger`](./index.md)