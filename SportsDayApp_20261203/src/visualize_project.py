import os
import ast
import argparse
import sys
from pathlib import Path

class ModuleVisitor(ast.NodeVisitor):
    """Parses Python files to extract import statements and map module dependencies."""
    def __init__(self, current_module, all_modules):
        self.current_module = current_module
        self.all_modules = all_modules
        self.imports = set()

    def visit_Import(self, node):
        for name in node.names:
            root_import = name.name.split('.')[0]
            if name.name in self.all_modules:
                self.imports.add(name.name)
            elif root_import in self.all_modules:
                self.imports.add(root_import)
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        if node.level > 0:
            parts = self.current_module.split('.')
            base = '.'.join(parts[:-node.level]) if len(parts) >= node.level else ''
            imported_module = f"{base}.{node.module}" if node.module else base
        else:
            imported_module = node.module

        if imported_module:
            if imported_module in self.all_modules:
                self.imports.add(imported_module)
            else:
                for name in node.names:
                    full_name = f"{imported_module}.{name.name}"
                    if full_name in self.all_modules:
                        self.imports.add(full_name)
        self.generic_visit(node)


class DatabaseModelVisitor(ast.NodeVisitor):
    """Statically extracts ORM schemas (SQLAlchemy, SQLModel, etc.) from class definitions."""
    def __init__(self):
        self.models = []

    def visit_ClassDef(self, node):
        is_model = False
        for base in node.bases:
            if isinstance(base, ast.Name) and any(m in base.id for m in ["Base", "Model"]):
                is_model = True
            elif isinstance(base, ast.Attribute) and base.attr == "Model":
                is_model = True

        fields = []
        relationships = []
        tablename = node.name

        for item in node.body:
            # 1. Capture explicit __tablename__ attributes
            if isinstance(item, ast.Assign):
                for target in item.targets:
                    if isinstance(target, ast.Name) and target.id == "__tablename__":
                        if isinstance(item.value, ast.Constant):
                            tablename = item.value.value
                        elif isinstance(item.value, ast.Str):
                            tablename = item.value.s

            # 2. Capture classical SQLAlchemy style columns
            if isinstance(item, ast.Assign) and len(item.targets) == 1:
                target = item.targets[0]
                if isinstance(target, ast.Name):
                    field_name = target.id
                    field_type = "unknown"
                    is_pk = False
                    is_fk = None
                    
                    if isinstance(item.value, ast.Call) and isinstance(item.value.func, ast.Name) and item.value.func.id == "Column":
                        if item.value.args:
                            type_arg = item.value.args[0]
                            if isinstance(type_arg, ast.Name):
                                field_type = type_arg.id
                            elif isinstance(type_arg, ast.Call) and isinstance(type_arg.func, ast.Name):
                                field_type = type_arg.func.id
                        
                        for kw in item.value.keywords:
                            if kw.arg == "primary_key" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                                is_pk = True
                        
                        for arg in item.value.args:
                            if isinstance(arg, ast.Call) and isinstance(arg.func, ast.Name) and arg.func.id == "ForeignKey":
                                if arg.args and isinstance(arg.args[0], ast.Constant):
                                    is_fk = arg.args[0].value
                        
                        fields.append({"name": field_name, "type": field_type, "pk": is_pk, "fk": is_fk})
                    
                    elif isinstance(item.value, ast.Call) and isinstance(item.value.func, ast.Name) and item.value.func.id == "relationship":
                        if item.value.args and isinstance(item.value.args[0], ast.Constant):
                            target_model = item.value.args[0].value
                            relationships.append({"target": target_model, "label": field_name})
            
            # 3. Capture Modern Annotation-based schemas (Pydantic / SQLModel / Mapped)
            elif isinstance(item, ast.AnnAssign):
                if isinstance(item.target, ast.Name):
                    field_name = item.target.id
                    field_type = "unknown"
                    
                    if isinstance(item.annotation, ast.Name):
                        field_type = item.annotation.id
                    elif isinstance(item.annotation, ast.Subscript):
                        if isinstance(item.annotation.slice, ast.Name):
                            field_type = item.annotation.slice.id
                    
                    is_pk = False
                    is_fk = None
                    
                    if item.value and isinstance(item.value, ast.Call):
                        for kw in item.value.keywords:
                            if kw.arg == "primary_key" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                                is_pk = True
                            if kw.arg == "foreign_key" and isinstance(kw.value, ast.Constant):
                                is_fk = kw.value.value
                    
                    fields.append({"name": field_name, "type": field_type, "pk": is_pk, "fk": is_fk})

        if is_model or any(f["pk"] or f["fk"] for f in fields):
            self.models.append({
                "class_name": node.name,
                "table_name": tablename.lower(),
                "fields": fields,
                "relationships": relationships
            })
        self.generic_visit(node)


def build_module_map(root_path):
    """Walks directory to find valid python modules."""
    all_modules = {}
    for r, _, files in os.walk(root_path):
        for file in files:
            if file.endswith(".py"):
                full_path = Path(r) / file
                rel_path = full_path.relative_to(root_path)
                module_parts = list(rel_path.parts)
                module_parts[-1] = module_parts[-1][:-3]  # Strip .py
                if module_parts[-1] == "__init__":
                    module_parts.pop()
                module_name = ".".join(module_parts)
                if module_name:
                    all_modules[module_name] = full_path
    return all_modules


def analyze_project(project_dir):
    root_path = Path(project_dir).resolve()
    if not root_path.exists():
        print(f"Error: Target directory '{project_dir}' does not exist.")
        sys.exit(1)

    print(f"Scanning files in: {root_path}")
    all_modules = build_module_map(root_path)
    dependencies = {}
    database_models = []

    for mod_name, file_path in all_modules.items():
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
            tree = ast.parse(content, filename=str(file_path))
            
            # Module Dependency Pass
            mod_visitor = ModuleVisitor(mod_name, all_modules)
            mod_visitor.visit(tree)
            dependencies[mod_name] = mod_visitor.imports

            # DB Schema Pass
            db_visitor = DatabaseModelVisitor()
            db_visitor.visit(tree)
            database_models.extend(db_visitor.models)
        except Exception as e:
            print(f"Skipping visualization analysis on {file_path} due to error: {e}")

    return dependencies, database_models


def to_mermaid_graph(dependencies):
    lines = ["graph TD"]
    for mod, deps in dependencies.items():
        if not deps:
            lines.append(f"    {mod}")
        for dep in deps:
            lines.append(f"    {mod} --> {dep}")
    return "\n".join(lines)


def to_mermaid_er(models):
    lines = ["erDiagram"]
    for model in models:
        tbl = model["table_name"]
        lines.append(f"    {tbl} {{")
        for f in model["fields"]:
            pk_str = "PK" if f["pk"] else ""
            fk_str = "FK" if f["fk"] else ""
            ftype = f["type"].replace(" ", "_")
            fname = f["name"]
            key_info = f"{pk_str} {fk_str}".strip()
            lines.append(f"        {ftype} {fname} {key_info}")
        lines.append("    }")

    for model in models:
        tbl = model["table_name"]
        for f in model["fields"]:
            if f["fk"]:
                fk_target = f["fk"].split('.')[0].lower()
                lines.append(f"    {tbl} }}|--|| {fk_target} : \"references\"")
        for r in model["relationships"]:
            target = r["target"].lower()
            lines.append(f"    {tbl} ||--o{{ {target} : \"{r['label']}\"")
    return "\n".join(lines)


def generate_html_report(dependency_mermaid, er_mermaid, output_file):
    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Enterprise Architecture Visualizer</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script type="module">
        import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs';
        mermaid.initialize({{ startOnLoad: true, theme: 'neutral', securityLevel: 'loose' }});
    </script>
    <style>
        .diagram-container {{
            background-color: white;
            border-radius: 8px;
            box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1);
            padding: 24px;
            min-height: 500px;
        }}
    </style>
</head>
<body class="bg-slate-50 text-slate-900 font-sans">
    <header class="bg-indigo-900 text-white p-6 shadow-md mb-8">
        <div class="max-w-7xl mx-auto flex justify-between items-center">
            <h1 class="text-2xl font-bold tracking-wide">📦 Gemini Architecture & DB Schema Viewer</h1>
            <span class="text-xs bg-indigo-700 px-3 py-1 rounded-full text-indigo-200">Static AST Analyzer</span>
        </div>
    </header>

    <main class="max-w-7xl mx-auto px-4">
        <!-- Navigation Tabs -->
        <div class="flex space-x-4 mb-6 border-b border-slate-200 pb-3">
            <button onclick="switchTab('modules')" id="tab-modules" class="px-5 py-2.5 bg-indigo-600 text-white font-medium rounded-lg shadow-sm transition-all duration-150">
                🌐 Module Dependencies
            </button>
            <button onclick="switchTab('schema')" id="tab-schema" class="px-5 py-2.5 bg-slate-200 text-slate-700 font-medium rounded-lg hover:bg-slate-300 transition-all duration-150">
                🗄️ Database Schema ERD
            </button>
        </div>

        <!-- Module Dependencies Section -->
        <div id="content-modules" class="block space-y-4">
            <div class="bg-white p-4 rounded-lg border border-slate-200">
                <p class="text-slate-600 text-sm">This diagram represents imports and structural dependencies across all mapped python modules.</p>
            </div>
            <div class="diagram-container">
                <pre class="mermaid">
{dependency_mermaid}
                </pre>
            </div>
        </div>

        <!-- Database Schema Section -->
        <div id="content-schema" class="hidden space-y-4">
            <div class="bg-white p-4 rounded-lg border border-slate-200">
                <p class="text-slate-600 text-sm">This ERD parses defined DB models, primary keys, relationships, and foreign key connections.</p>
            </div>
            <div class="diagram-container">
                <pre class="mermaid">
{er_mermaid}
                </pre>
            </div>
        </div>
    </main>

    <script>
        function switchTab(tabId) {{
            const modulesTab = document.getElementById('tab-modules');
            const schemaTab = document.getElementById('tab-schema');
            const modulesContent = document.getElementById('content-modules');
            const schemaContent = document.getElementById('content-schema');

            if (tabId === 'modules') {{
                modulesContent.classList.remove('hidden');
                schemaContent.classList.add('hidden');
                modulesTab.className = "px-5 py-2.5 bg-indigo-600 text-white font-medium rounded-lg shadow-sm transition-all";
                schemaTab.className = "px-5 py-2.5 bg-slate-200 text-slate-700 font-medium rounded-lg hover:bg-slate-300 transition-all";
            }} else {{
                modulesContent.classList.add('hidden');
                schemaContent.classList.remove('hidden');
                modulesTab.className = "px-5 py-2.5 bg-slate-200 text-slate-700 font-medium rounded-lg hover:bg-slate-300 transition-all";
                schemaTab.className = "px-5 py-2.5 bg-indigo-600 text-white font-medium rounded-lg shadow-sm transition-all";
            }}
        }}
    </script>
</body>
</html>"""

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(html_content)
    print(f"Successfully generated visualizer report at: {output_file}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Map python code architecture and SQL schema to a visual diagram report.")
    parser.add_argument("directory", help="Path to your application directory to analyze.")
    parser.add_argument("-o", "--output", default="architecture_report.html", help="Path to write output HTML report.")
    args = parser.parse_args()

    deps, schemas = analyze_project(args.directory)
    dep_mermaid = to_mermaid_graph(deps)
    er_mermaid = to_mermaid_er(schemas)

    generate_html_report(dep_mermaid, er_mermaid, args.output)
