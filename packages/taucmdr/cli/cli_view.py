#
# Copyright (c) 2015-2026, ParaTools, Inc.
# All rights reserved.
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions are met:
# (1) Redistributions of source code must retain the above copyright notice,
#     this list of conditions and the following disclaimer.
# (2) Redistributions in binary form must reproduce the above copyright notice,
#     this list of conditions and the following disclaimer in the documentation
#     and/or other materials provided with the distribution.
# (3) Neither the name of ParaTools, Inc. nor the names of its contributors may
#     be used to endorse or promote products derived from this software without
#     specific prior written permission.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
# FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
# OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
#
"""A command line data `view`.

See http://en.wikipedia.org/wiki/Model-view-controller
"""

import sys
from datetime import datetime, timezone
import termcolor
from texttable import Texttable as OriginalTexttable
from taucmdr import EXIT_SUCCESS
from taucmdr import logger, util, cli
from taucmdr.error import UniqueAttributeError, InternalError, ModelError, ProjectSelectionError
from taucmdr.cf.storage import StorageError
from taucmdr.cf.storage.project import ProjectStorageError
from taucmdr.cf.storage.levels import SYSTEM_STORAGE, USER_STORAGE, PROJECT_STORAGE
from taucmdr.model.project import Project
from taucmdr.cli import arguments
from taucmdr.cli.command import AbstractCommand
from taucmdr.cli.json_output import add_format_flag, json_output

LOGGER = logger.get_logger(__name__)

class Texttable(OriginalTexttable):
    """Extend the Texttable class to print header rows in bold."""

    def _draw_line(self, line, isheader=False):
        """Override original `Texttable`'s `_draw_line()` method to make headers bold.

        Draws a line by looping over a single cell length, over all the cells, making any header text bold.
        A better place to implement this would have been `_splitit()` but the logic in texttable does not strip
        ANSI escape sequences and treats them as printable characters.  texttable 1.6.3 and 1.7.1 have the same
        `_draw_line`.  Adapted from texttable v1.6.3:
        https://github.com/foutaise/texttable/blob/4073cefdfc4e5c50ed587909875b64b005c70df8/texttable.py#L657-L686
        """

        line = self._splitit(line, isheader)
        space = " "
        out = ""
        for i in range(len(line[0])):
            if self._has_border():
                out += "%s " % self._char_vert
            length = 0
            for cell, width, align in zip(line, self._width, self._align):
                length += 1
                cell_line = cell[i]
                fill = width - len(cell_line)
                if isheader:
                    align = self._header_align[length - 1]
                    if sys.stdout.isatty():
                        cell_line = termcolor.colored(cell_line, attrs=["bold"])
                if align == "r":
                    out += fill * space + cell_line
                elif align == "c":
                    out += (int(fill / 2) * space + cell_line \
                            + int(fill / 2 + fill % 2) * space)
                else:
                    out += cell_line + fill * space
                if length < len(line):
                    out += " %s " % [space, self._char_vert][self._has_vlines()]
            out += "%s\n" % ['', space + self._char_vert][self._has_border()]
        return out


class AbstractCliView(AbstractCommand):
    """A command that works as a `view` for a `controller`.

    See http://en.wikipedia.org/wiki/Model-view-controller

    Attributes:
        controller (class): The controller class for this view's data.
        model_name (str): The lower-case name of the model.
    """
    # pylint: disable=abstract-method

    def __init__(self, model, module_name,
                 summary_fmt=None, help_page_fmt=None, group=None, include_storage_flag=True):
        self.model = model
        self.model_name = self.model.name.lower()
        format_fields = {'model_name': self.model_name}
        if not summary_fmt:
            summary_fmt = "Create and manage %(model_name)s configurations."
        self.include_storage_flag = include_storage_flag
        super().__init__(module_name, format_fields=format_fields, summary_fmt=summary_fmt,
                                              help_page_fmt=help_page_fmt, group=group)


class RootCommand(AbstractCliView):
    """A command with subcommands for actions."""

    def _construct_parser(self):
        usage = "%s <subcommand> [arguments]" % self.command
        epilog = ['', cli.commands_description(self.module_name), '',
                  "See `%s <subcommand> --help` for more information on a subcommand." % self.command]
        parser = arguments.get_parser(prog=self.command, usage=usage,
                                      description=self.summary, epilog='\n'.join(epilog))
        parser.add_argument('subcommand',
                            help="See 'subcommands' below",
                            metavar='<subcommand>')
        parser.add_argument('options',
                            help="Arguments to be passed to <subcommand>",
                            metavar='[arguments]',
                            nargs=arguments.REMAINDER)
        return parser

    def main(self, argv):
        args = self._parse_args(argv)
        return cli.execute_command([args.subcommand], args.options, self.module_name)


class CreateCommand(AbstractCliView):
    """Base class for the `create` command of command line views."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault('summary_fmt', "Create %(model_name)s configurations.")
        super().__init__(*args, **kwargs)

    def _construct_parser(self):
        usage = f"{self.command} <{self.model_name}_{self.model.key_attribute}> [arguments]"
        parser = arguments.get_parser_from_model(self.model,
                                                 prog=self.command,
                                                 usage=usage,
                                                 description=self.summary)
        if self.include_storage_flag:
            arguments.add_storage_flag(parser, "create", self.model_name)
        return parser

    def _create_record(self, store, data):
        """Create the model record.

        Args:
            store (AbstractStorage): Storage to contain the record.
            data (dict): Record data.

        Returns:
            int: :any:`EXIT_SUCCESS` if successful.

        Raises:
            UniqueAttributeError: A record with the same unique attribute already exists.
        """
        ctrl = self.model.controller(store)
        key_attr = self.model.key_attribute
        key = data[key_attr]
        try:
            ctrl.create(data)
        except UniqueAttributeError:
            self.parser.error(f"A {self.model_name} with {key_attr}='{key}' already exists")
        if ctrl.storage is PROJECT_STORAGE:
            from taucmdr.cli.commands.project.edit import COMMAND as project_edit_cmd
            try:
                proj = Project.selected()
            except ProjectSelectionError:
                self.logger.info("Created a new %s '%s'. Use `%s` to add the new %s to a project.",
                                 self.model_name, key, project_edit_cmd, self.model_name)
            else:
                project_edit_cmd.main([proj['name'], '--add', key])
        else:
            self.logger.info("Created a new %s-level %s: '%s'.", ctrl.storage.name, self.model_name, key)
        return EXIT_SUCCESS

    def main(self, argv):
        args = self._parse_args(argv)
        store = arguments.parse_storage_flag(args)[0]
        data = {attr: getattr(args, attr) for attr in self.model.attributes if hasattr(args, attr)}
        return self._create_record(store, data)

class DeleteCommand(AbstractCliView):
    """Base class for the `delete` subcommand of command line views."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault('summary_fmt', "Delete %(model_name)s configurations.")
        super().__init__(*args, **kwargs)

    def _construct_parser(self):
        key_attr = self.model.key_attribute
        usage = f"{self.command} <{self.model_name}_{key_attr}> [arguments]"
        epilog = util.color_text("WARNING: THIS OPERATION IS NOT REVERSIBLE!", 'yellow', attrs=['bold'])
        parser = arguments.get_parser(prog=self.command,
                                      usage=usage,
                                      description=self.summary,
                                      epilog=epilog)
        parser.add_argument(key_attr,
                            help=f"{key_attr.capitalize()} of {self.model_name} configuration to delete",
                            nargs="+",
                            metavar=f'<{self.model_name}_{key_attr}>')
        if self.include_storage_flag:
            arguments.add_storage_flag(parser, "delete", self.model_name)
        return parser

    def _delete_record(self, store, key):
        key_attr = self.model.key_attribute
        ctrl = self.model.controller(store)
        if not ctrl.exists({key_attr: key}):
            self.parser.error(f"No {store.name}-level {self.model_name} with {key_attr}='{key}'.")
        ctrl.delete({key_attr: key})
        self.logger.info("Deleted %s '%s'", self.model_name, key)
        return EXIT_SUCCESS

    def main(self, argv):
        args = self._parse_args(argv)
        store = arguments.parse_storage_flag(args)[0]
        keys = getattr(args, self.model.key_attribute)
        for key in keys:
            self._delete_record(store, key)
        return EXIT_SUCCESS


class EditCommand(AbstractCliView):
    """Base class for the `edit` subcommand of command line views."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault('summary_fmt', "Modify %(model_name)s configurations.")
        self.include_new_key_flag = kwargs.pop('include_new_key_flag', True)
        super().__init__(*args, **kwargs)

    def _construct_parser(self):
        key_attr = self.model.key_attribute
        usage = f"{self.command} <{self.model_name}_{key_attr}> [arguments]"
        parser = arguments.get_parser_from_model(self.model,
                                                 use_defaults=False,
                                                 prog=self.command,
                                                 usage=usage,
                                                 description=self.summary)
        if self.include_new_key_flag:
            group = parser.add_argument_group('%s arguments' % self.model_name)
            group.add_argument('--new-%s' % key_attr,
                               help="change the configuration's %s" % key_attr,
                               metavar='<new_%s>' % key_attr,
                               dest='new_key',
                               default=arguments.SUPPRESS)
        if self.include_storage_flag:
            arguments.add_storage_flag(parser, "modify", self.model_name)
        return parser

    def _update_record(self, store, data, key):
        ctrl = self.model.controller(store)
        key_attr = self.model.key_attribute
        if not ctrl.exists({key_attr: key}):
            self.parser.error(f"No {ctrl.storage.name}-level {self.model_name} with {key_attr}='{key}'.")
        ctrl.update(data, {key_attr: key})
        self.logger.info("Updated %s '%s'", self.model_name, key)
        return EXIT_SUCCESS

    def main(self, argv):
        args = self._parse_args(argv)
        store = arguments.parse_storage_flag(args)[0]
        data = {attr: getattr(args, attr) for attr in self.model.attributes if hasattr(args, attr)}
        key_attr = self.model.key_attribute
        try:
            data[key_attr] = args.new_key
        except AttributeError:
            pass
        key = getattr(args, key_attr)
        return self._update_record(store, data, key)


class ListCommand(AbstractCliView):
    """Base class for the `list` subcommand of command line views."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault('summary_fmt', "Show %(model_name)s configuration data.")
        default_style = kwargs.pop('default_style', 'dashboard')
        dashboard_columns = kwargs.pop('dashboard_columns', None)
        title_fmt = kwargs.pop('title_fmt', "%(model_name)s Configurations (%(storage_path)s)")
        super().__init__(*args, **kwargs)
        key_attr = self.model.key_attribute
        self._format_fields = {'command': self.command, 'model_name': self.model_name, 'key_attr': key_attr}
        self.default_style = default_style
        self.dashboard_columns = dashboard_columns or [{'header': key_attr.title(), 'value': key_attr}]
        self.title_fmt = title_fmt

    def short_format(self, models):
        """Format modeled records in short format.

        Args:
            models: Modeled records to format.

        Returns:
            str: Record data in short format.
        """
        return [str(model[self.model.key_attribute]) for model in models]

    def dashboard_format(self, records):
        """Format modeled records in dashboard format.

        Args:
            records: Modeled records to format.

        Returns:
            str: Record data in dashboard format.
        """
        title = util.hline(self.title_fmt % {'model_name': records[0].name.capitalize(),
                                             'storage_path': records[0].storage}, 'cyan')
        header_row = [col['header'] for col in self.dashboard_columns]
        rows = [header_row]
        for record in records:
            populated = record.populate(context=False)
            row = []
            for col in self.dashboard_columns:
                if 'value' in col:
                    try:
                        cell = populated[col['value']]
                    except KeyError:
                        cell = 'N/A'
                elif 'yesno' in col:
                    cell = 'Yes' if populated.get(col['yesno'], False) else 'No'
                elif 'function' in col:
                    cell = col['function'](populated)
                else:
                    raise InternalError("Invalid column definition: %s" % col)
                row.append(cell)
            rows.append(row)
        table = Texttable(logger.LINE_WIDTH)
        table.set_cols_align([col.get('align', 'c') for col in self.dashboard_columns])
        table.add_rows(rows)
        return [title, table.draw(), '']

    def _format_long_item(self, key, val):
        attrs = self.model.attributes[key]
        if 'collection' in attrs:
            foreign_model = attrs['collection']
            foreign_keys = []
            for foreign_record in val:
                try:
                    foreign_keys.append(str(foreign_record[foreign_model.key_attribute]))
                except (AttributeError, ModelError):
                    foreign_keys.append(str(foreign_record))
            val = ', '.join(foreign_keys)
        elif 'model' in attrs:
            foreign_model = attrs['model']
            try:
                val = str(val[foreign_model.key_attribute])
            except (AttributeError, ModelError):
                val = str(val)
        elif 'type' in attrs:
            if attrs['type'] == 'boolean':
                val = str(bool(val))
            elif attrs['type'] == 'array':
                val = ', '.join(str(x) for x in val)
            elif attrs['type'] != 'string':
                val = str(val)
        else:
            raise InternalError(f"Attribute has no type: {attrs}, {val}")
        description = attrs.get('description', 'No description')
        description = description[0].upper() + description[1:] + "."
        flags = ', '.join(flag for flag in attrs.get('argparse', {'flags': ('N/A',)})['flags'])
        return [key, val, flags, description]

    def long_format(self, records):
        """Format records in long format.

        Args:
            records: Controlled records to format.

        Returns:
            str: Record data in long format.
        """
        title = util.hline(self.title_fmt % {'model_name': records[0].name.capitalize(),
                                             'storage_path': records[0].storage}, 'cyan')
        retval = [title]
        for record in records:
            rows = [['Attribute', 'Value', 'Command Flag', 'Description']]
            populated = record.populate(context=False)
            for key, val in sorted(populated.items()):
                if key != self.model.key_attribute:
                    rows.append(self._format_long_item(key, val))
            table = Texttable(logger.LINE_WIDTH)
            table.set_cols_align(['r', 'c', 'l', 'l'])
            table.set_deco(Texttable.HEADER | Texttable.VLINES)
            table.add_rows(rows)
            retval.append(util.hline(populated[self.model.key_attribute], 'cyan'))
            retval.extend([table.draw(), ''])
        return retval

    def json_value(self, key, val):
        """Convert a populated attribute value to a JSON-serializable value.

        Args:
            key (str): Attribute name.
            val: Attribute value from the record's ``populate()``.

        Returns:
            The key of a referenced record (or None), a list of keys for a collection, an ISO 8601 UTC
            string for a datetime, or `val` unchanged.

        Raises:
            InternalError: `key` references a model that has no key attribute.
        """
        attrs = self.model.attributes[key]
        if 'model' in attrs:
            if val is None:
                return None
            return val[self._foreign_key_attribute(attrs['model'])]
        if 'collection' in attrs:
            foreign_key = self._foreign_key_attribute(attrs['collection'])
            return [foreign_record[foreign_key] for foreign_record in val]
        if attrs.get('type') == 'datetime':
            try:
                parsed = datetime.fromisoformat(val)
            except (TypeError, ValueError):
                return val
            # Timestamps are stored as naive UTC.
            return parsed.replace(tzinfo=timezone.utc).isoformat().replace('+00:00', 'Z')
        return val

    def _foreign_key_attribute(self, foreign_model):
        try:
            return foreign_model.key_attribute
        except ModelError as err:
            raise InternalError(f"{self.model_name} list must override json_value to convert "
                                f"{foreign_model.name} references") from err

    def short_data(self, records):
        """Convert model records to short-style JSON data.

        Args:
            records: Model records to convert.

        Returns:
            list: The records' key values.
        """
        return [record[self.model.key_attribute] for record in records]

    def long_data(self, records):
        """Convert model records to long-style JSON data.

        Args:
            records: Model records to convert.

        Returns:
            list: dictionary of all populated attributes per record, keyed by attribute name.
        """
        return [{key: self.json_value(key, val) for key, val in record.populate(context=False).items()}
                for record in records]

    def dashboard_data(self, records):
        """Convert modeled records to dashboard-style JSON data.

        Each dashboard column becomes one dictionary entry. ``value`` and ``yesno`` columns are keyed
        by attribute name; ``function`` columns are keyed by the column's ``key`` and hold the result of
        its ``raw`` function if it has one, or else its ``function``.

        Args:
            records: Model records to convert.

        Returns:
            list: One dictionary per record.

        Raises:
            InternalError: A column definition is invalid or a ``function`` column has no ``key``.
        """
        data = []
        for record in records:
            populated = record.populate(context=False)
            row = {}
            for col in self.dashboard_columns:
                if 'value' in col:
                    attr = col['value']
                    row[attr] = self.json_value(attr, populated[attr]) if attr in populated else None
                elif 'yesno' in col:
                    row[col['yesno']] = bool(populated.get(col['yesno'], False))
                elif 'function' in col:
                    if 'key' not in col:
                        raise InternalError("Dashboard column has no JSON key: %s" % col)
                    row[col['key']] = col.get('raw', col['function'])(populated)
                else:
                    raise InternalError("Invalid column definition: %s" % col)
            data.append(row)
        return data

    def records_data(self, records, style):
        """Convert model records to JSON data in a given style.

        Args:
            records: Modeled records to convert.
            style (str): One of 'short', 'long', or 'dashboard'.

        Returns:
            list: Record data from the style's ``<style>_data`` method.
        """
        return getattr(self, style + '_data')(records)

    def _construct_parser(self):
        key_str = self.model_name + '_' + self.model.key_attribute
        usage_head = ("%(command)s [%(key_str)s] [%(key_str)s] ... [arguments]" %
                      {'command': self.command, 'key_str': key_str})
        parser = arguments.get_parser(prog=self.command,
                                      usage=usage_head,
                                      description=self.summary)
        parser.add_argument('keys',
                            help=("Show only %(model_name)ss with the given %(key_attr)ss" % self._format_fields),
                            metavar=key_str,
                            nargs='*',
                            default=arguments.SUPPRESS)
        style_dest = 'style'
        style_group = parser.add_mutually_exclusive_group()
        style_group.add_argument('-s', '--short',
                                 help="show minimal %(model_name)s data" % self._format_fields,
                                 const='short', action='store_const', dest=style_dest,
                                 default=arguments.SUPPRESS)
        style_group.add_argument('-d', '--dashboard',
                                 help="show %(model_name)s data in a fancy dashboard" % self._format_fields,
                                 const='dashboard', action='store_const', dest=style_dest,
                                 default=arguments.SUPPRESS)
        style_group.add_argument('-l', '--long',
                                 help="show all %(model_name)s data in a list" % self._format_fields,
                                 const='long', action='store_const', dest=style_dest,
                                 default=arguments.SUPPRESS)
        parser.add_argument('-p', '--project',
                            help="Use PROJECT instead of the selected project",
                            type=str,
                            default=None)
        if self.include_storage_flag:
            arguments.add_storage_flag(parser, "show", self.model_name, plural=True, exclusive=False)
        add_format_flag(parser)
        return parser

    def _list_records(self, storage_levels, keys, style, context=True):
        """Shows record data via `print`.

        Args:
            storage_levels (list): Storage levels to query, e.g. ['user', 'project']
            keys (list): Keys to match to the model's key attribute.
            style (str): Style in which to format records.

        Returns:
            int: :any:`EXIT_SUCCESS` if successful.
        """
        project_ctl = self.model.controller(PROJECT_STORAGE)
        user_ctl = self.model.controller(USER_STORAGE)
        system_ctl = self.model.controller(SYSTEM_STORAGE) if SYSTEM_STORAGE is not None else None

        system = 'system' in storage_levels
        user = USER_STORAGE.name in storage_levels
        project = PROJECT_STORAGE.name in storage_levels or not (user or system)

        parts = []
        if system:
            parts.extend(self._format_records(system_ctl, style, keys, context=context))
        if user:
            parts.extend(self._format_records(user_ctl, style, keys, context=context))
        if project:
            parts.extend(self._format_records(project_ctl, style, keys, context=context))
        if style == 'dashboard':
            # Show record counts (not the records themselves) for other storage levels
            if not system and system_ctl is not None:
                parts.extend(self._count_records(system_ctl))
            if not user:
                parts.extend(self._count_records(user_ctl))
            if not project:
                parts.extend(self._count_records(project_ctl))
        print('\n'.join(parts))
        return EXIT_SUCCESS

    def _json_records(self, storage_levels, keys, style, context):
        system = 'system' in storage_levels
        user = USER_STORAGE.name in storage_levels
        project = PROJECT_STORAGE.name in storage_levels or not (user or system)
        document = {}
        for selected, storage in (system, SYSTEM_STORAGE), (user, USER_STORAGE), (project, PROJECT_STORAGE):
            if selected:
                try:
                    records = self._retrieve_records(self.model.controller(storage), keys, context=context)
                except ProjectStorageError:
                    # Outside a project there are no project-level records; other storage errors are failures.
                    records = []
                document[storage.name] = self.records_data(records, style)
        return document

    def _list_style(self, args):
        fmt = getattr(args, 'format', 'text')
        return getattr(args, 'style', None) or ('long' if fmt == 'json' else self.default_style)

    def _project_filter(self, args):
        if not args.project:
            return True
        matching = Project.controller().one({'name': args.project})
        if not matching:
            LOGGER.debug("Project %s not found", args.project)
            self.parser.error(f"There is no project named '{args.project}'.")
        LOGGER.debug("Using project %s", matching.eid)
        return [('project', matching.eid), ('projects', matching.eid)]

    def main(self, argv):
        args = self._parse_args(argv)
        keys = getattr(args, 'keys', None)
        fmt = getattr(args, 'format', 'text')
        style = self._list_style(args)
        storage_levels = [l.name for l in arguments.parse_storage_flag(args)]
        if fmt == 'json':
            with json_output() as emit:
                context = self._project_filter(args)
                emit(self._json_records(storage_levels, keys, style, context))
            return EXIT_SUCCESS
        context = self._project_filter(args)
        return self._list_records(storage_levels, keys, style, context=context)

    def _retrieve_records(self, ctrl, keys, context=True):
        """Retrieve modeled data from the controller.

        Args:
            ctrl (Controller): Controller for the data model.
            keys (list): Keys to match to the model's key attribute.

        Returns:
            list: Model records.
        """
        if not keys:
            records = ctrl.all(context=context)
        else:
            key_attr = self.model.key_attribute
            if len(keys) == 1:
                records = ctrl.search({key_attr: keys[0]}, context=context)
                if not records:
                    self.parser.error(f"No {self.model_name} with {key_attr}='{keys[0]}'")
            else:
                records = ctrl.search([{key_attr: key} for key in keys], context=context)
                for i, record in enumerate(records):
                    if not record:
                        self.parser.error(f"No {self.model_name} with {key_attr}='{keys[i]}'")
        return records

    def _format_records(self, ctrl, style, keys=None, context=True):
        """Format records in a given style.

        Retrieves records for controller `ctrl` and formats them.

        Args:
            ctrl (Controller): Controller for the data model.
            style (str): Style in which to format records.
            keys (list): Keys to match to the model's key attribute.

        Returns:
            list: Record data as formatted strings.
        """
        try:
            records = self._retrieve_records(ctrl, keys, context=context)
        except StorageError:
            records = []
        if not records:
            parts = ["No %ss." % self.model_name]
        else:
            formatter = getattr(self, style+'_format')
            parts = formatter(records)
        return parts

    def _count_records(self, ctrl):
        """Print a record count to stdout.

        Args:
            controller (Controller): Controller for the data model.
        """
        level = ctrl.storage.name
        try:
            count = ctrl.count()
        except StorageError:
            count = 0
        fields = dict(self._format_fields, count=count, level=level, level_flag=arguments.STORAGE_LEVEL_FLAG)
        if count == 1:
            return ["There is 1 %(level)s %(model_name)s."
                    " Type `%(command)s -%(level_flag)s %(level)s` to list it." % fields]
        if count > 1:
            return ["There are %(count)d %(level)s %(model_name)ss."
                    " Type `%(command)s -%(level_flag)s %(level)s` to list them." % fields]
        #return ["There are no %(level)s %(model_name)ss." % fields]
        return []


class CopyCommand(CreateCommand):
    """Base class for the `copy` subcommand of command line views."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault('summary_fmt', "Copy and modify %(model_name)s configurations.")
        super().__init__(*args, **kwargs)

    def _construct_parser(self):
        key_attr = self.model.key_attribute
        usage = f"{self.command} <{self.model_name}_{key_attr}> <copy_{key_attr}> [arguments]"
        parser = arguments.get_parser_from_model(self.model,
                                                 use_defaults=False,
                                                 prog=self.command,
                                                 usage=usage,
                                                 description=self.summary)
        group = parser.add_argument_group('%s arguments' % self.model_name)
        group.add_argument('copy_%s' % key_attr,
                           help=f"new {self.model_name} configuration's {key_attr}",
                           metavar='<copy_%s>' % key_attr,
                           default=arguments.SUPPRESS)
        if self.include_storage_flag:
            arguments.add_storage_flag(parser, "copy", self.model_name)
        return parser

    def _copy_record(self, store, updates, key):
        ctrl = self.model.controller(store)
        key_attr = self.model.key_attribute
        matching = ctrl.search({key_attr: key})
        if not matching:
            self.parser.error(f"No {ctrl.storage.name}-level {self.model_name} with {key_attr}='{key}'.")
        if len(matching) > 1:
            raise InternalError("More than one %s-level %s with %s='%s' exists!" %
                                (ctrl.storage.name, self.model_name, key_attr, key))
        found = matching[0]
        data = dict(found)
        data.update(updates)
        return self._create_record(store, data)

    def main(self, argv):
        args = self._parse_args(argv)
        store = arguments.parse_storage_flag(args)[0]
        data = {attr: getattr(args, attr) for attr in self.model.attributes if hasattr(args, attr)}
        key_attr = self.model.key_attribute
        try:
            data[key_attr] = getattr(args, 'copy_%s' % key_attr)
        except AttributeError:
            pass
        key = getattr(args, key_attr)
        return self._copy_record(store, data, key)
