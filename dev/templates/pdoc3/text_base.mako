## Define mini-templates for each portion of the document.

## Top Dependencies

<%!
    import re

    def heading(level, text, prefix='', suffix=''):
        return f"{'#' * level} {text}\n"

    def indent(s, spaces=4):
        new = s.replace('\n', '\n' + ' ' * spaces)
        return ' ' * spaces + new.strip()

    def submodule_list_item(submodule):
        name = submodule.name
        return f"- [{name}](./" + name.split(".")[-1] + ('/README' if submodule.is_package else '') + ".md)"

    def go_back_to_index(module, top_bar: bool = False, bottom_bar: bool = False):
        bar = "---"
        name = module.name
        name_parts = name.split(".")
        if len(name_parts) == 1:
            return ""
        dots_multiplier = 1
        if module.is_package:
            dots_multiplier = 2
        return ("\n\n" + bar if top_bar else "") + "\n\n[← Go back to `" + ".".join(name_parts[:-1]) + f"`]({"." * dots_multiplier}/README.md)\n\n" + (bar + "\n\n" if bottom_bar else "")
%>

<%def name="function(func, level=2)" buffered="True">
<%
    returns = show_type_annotations and func.return_annotation() or ''
    if returns:
        returns = ' -> ' + returns.replace('\xa0', ' ')
    params_list = func.params(annotate=show_type_annotations)
    params = ", ".join(p.replace('\xa0', ' ') for p in params_list)
    funcdef = func.funcdef()
    doc = func.docstring.strip() if func.docstring else ""
    if doc == 'The type of the None singleton.':
        doc = ""
%>
${heading(level, func.name)}
```python
${funcdef} ${func.name}(${params})${returns}
```
% if doc:

${doc}
% endif
</%def>

<%def name="variable(var, level=2)" buffered="True">
<%
    annotation = show_type_annotations and var.type_annotation() or ''
    if annotation:
        annotation = annotation.replace('\xa0', ' ')
    doc = var.docstring.strip() if var.docstring else ""
    if doc == 'The type of the None singleton.':
        doc = ""
%>
${heading(level, var.name)}
% if annotation:
```python
${var.name}: ${annotation}
```
% endif
% if doc:

${doc}
% endif
</%def>

<%def name="class_(cls, level)" buffered="True">
<%
    params_list = cls.params(annotate=show_type_annotations)
    params = ", ".join(p.replace('\xa0', ' ') for p in params_list)
    doc = ""
    if getattr(cls, 'obj', None) and getattr(cls.obj, '__doc__', None) is not None:
        doc = cls.docstring.strip() if cls.docstring else ""
        if doc == 'The type of the None singleton.':
            doc = ""
        doc = doc.replace('(../concepts/models.md)', '(https://docs.pydantic.dev/latest/concepts/models/)')
%>
${heading(level, cls.name)}
% if params:
```python
class ${cls.name}(${params})
```
% else:
```python
class ${cls.name}
```
% endif
% if doc:

${doc}
% endif
<%
  class_vars = cls.class_variables(show_inherited_members, sort=sort_identifiers)
  static_methods = cls.functions(show_inherited_members, sort=sort_identifiers)
  inst_vars = cls.instance_variables(show_inherited_members, sort=sort_identifiers)
  methods = cls.methods(show_inherited_members, sort=sort_identifiers)
  mro = cls.mro()
  subclasses = cls.subclasses()
%>
% if mro:
${heading(level + 1, 'Ancestors (in MRO)')}
% for c in mro:
- ${c.refname}
% endfor

% endif
% if subclasses:
${heading(level + 1, 'Descendants')}
% for c in subclasses:
- ${c.refname}
% endfor

% endif
% if class_vars:
${heading(level + 1, 'Class variables')}
% for v in class_vars:
${variable(v, level + 2)}

% endfor
% endif
% if static_methods:
${heading(level + 1, 'Static methods')}
% for f in static_methods:
${function(f, level + 2)}

% endfor
% endif
% if inst_vars:
${heading(level + 1, 'Instance variables')}
% for v in inst_vars:
${variable(v, level + 2)}

% endfor
% endif
% if methods:
${heading(level + 1, 'Methods')}
% for m in methods:
${function(m, level + 2)}

% endfor
% endif
</%def>


## Start the output logic for an entire module.

<%
  variables = module.variables(sort=sort_identifiers)
  classes = module.classes(sort=sort_identifiers)
  functions = module.functions(sort=sort_identifiers)
  submodules = module.submodules()
  heading_text = 'Namespace' if module.is_namespace else 'Module'
%>

${heading(1, heading_text + " " + module.name)}
% if module.docstring:

${module.docstring.strip()}
% endif

${go_back_to_index(module)}
% if submodules:
${heading(2, 'Sub-modules')}
% for m in submodules:
${submodule_list_item(m)}
% endfor

% endif
% if variables:
${heading(2, 'Variables')}
% for v in variables:
${variable(v, 3)}

% endfor
% endif
% if functions:
${heading(2, 'Functions')}
% for f in functions:
${function(f, 3)}

% endfor
% endif
% if classes:
${heading(2, 'Classes')}
% for c in classes:
${class_(c, 3)}

% endfor
% endif
${go_back_to_index(module, top_bar=True)}
