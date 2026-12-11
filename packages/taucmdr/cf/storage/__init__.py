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
"""
TAU Storage Containers.

A storage container provides a record database, a persistent filesystem, and a key/value store.
The database is accessed via member methods like :py:meth:`AbstractStorage.insert`,
:py:meth:`AbstractStorage.search`, etc.
The filesystem is accessed via its filesystem prefix (e.g. ``/usr/local/packages``) via
:py:meth:`AbstractStorage.prefix`.
The key/value store is accessed via the `[]` operator, i.e. treat the storage object like a dictionary.
"""


from abc import ABCMeta, abstractmethod
from taucmdr.error import Error


class StorageError(Error):
    """Indicates a failure in the storage system."""

    message_fmt = ("%(value)s\n"
                   "%(hints)s\n")


def damaged_database_error(dbfile, reason):
    """Return the error for a database file that exists but can't be parsed.

    Args:
        dbfile (str): Path to the database file.
        reason: Why the file can't be parsed, such as the exception raised by the parser.

    Returns:
        StorageError: The error to raise.
    """
    return StorageError(f"Database file '{dbfile}' is damaged and can't be read: {reason}")


class StorageRecord(dict):
    """A record in the storage container's database.

    Attributes:
        storage: Storage container whose database contains this record.
        eid: Element identifier value.
    """
    #: Element identifier type.
    eid_type = None

    def __init__(self, storage, eid, element):
        super().__init__(element)
        self.storage = storage
        self.eid = eid

    def __hash__(self):
        return hash(self.eid)


class AbstractStorage(metaclass=ABCMeta):
    """Abstract base class for storage containers.

    A storage container provides a record database, a persistent filesystem, and a key/value store.
    The database is accessed via member methods like :py:meth:`insert`, :py:meth:`search`, etc.
    The filesystem is accessed via its filesystem prefix (e.g. ``/usr/local/packages``) via :py:meth:`prefix`.
    The key/value store is accessed via the `[]` operator, i.e. treat the storage object like a dictionary.

    Attributes:
        name (str): The storage container's name, e.g. "system" or "user".
    """

    Record = StorageRecord

    def __init__(self, name: str):
        self.name = name

    def __str__(self):
        return self.name

    @abstractmethod
    def __len__(self):
        """Return the number of items in the key/value store."""

    @abstractmethod
    def __getitem__(self, key):
        """Retrieve a value from the key/value store."""

    @abstractmethod
    def __setitem__(self, key, value):
        """Store a value in the key/value store."""

    @abstractmethod
    def __delitem__(self, key):
        """Remove a value from the key/value store."""

    @abstractmethod
    def __contains__(self, key):
        """Returns True if ``key`` maps to a value is in the key/value store."""

    @abstractmethod
    def __iter__(self):
        """Iterate over keys in the key/value store."""

    @abstractmethod
    def keys(self):
        """Iterate over keys in the key/value store."""

    @abstractmethod
    def values(self):
        """Iterate over values in the key/value store."""

    @abstractmethod
    def items(self):
        """Iterate over items in the key/value store."""

    @abstractmethod
    def connect_filesystem(self, *args, **kwargs):
        """Prepares the store filesystem for reading and writing."""

    @abstractmethod
    def disconnect_filesystem(self, *args, **kwargs):
        """Makes the store filesystem unreadable and unwritable."""

    @abstractmethod
    def connect_database(self, *args, **kwargs):
        """Open the database for reading and writing."""

    @abstractmethod
    def disconnect_database(self, *args, **kwargs):
        """Close the database for reading and writing."""

    @property
    @abstractmethod
    def prefix(self) -> str:
        """Get the filesystem prefix for file storage.

        The filesystem must be persistent and provide the usual POSIX filesystem calls.
        In particular, GNU software packages should be installable in the filesystem.

        Returns:
            str: Absolute path in the filesystem.
        """

    @abstractmethod
    def database_exists(self):
        """Determine if the database file backing this Storage object exists.

        Returns:
            bool: True if database exists; false otherwise.
        """

    @abstractmethod
    def __enter__(self):
        """Initiates the database transaction."""

    @abstractmethod
    def __exit__(self, ex_type, value, traceback):
        """Finalizes the database transaction."""

    @abstractmethod
    def table(self, table_name):
        """Return a handle to a table.

        Return a handle to the named table or, if `table_name` is None, return the default table.

        Args:
            table_name (str): Name of the table or None.

        Returns:
            object: A database table object.
        """

    @abstractmethod
    def count(self, table_name=None):
        """Count the records in the database.

        Args:
            table_name (str): Name of the table to operate on.  See :any:`AbstractStorage.table`.

        Returns:
            int: Number of records in the table.
        """

    @abstractmethod
    def get(self, keys, table_name=None, match_any=False):
        """Find a single record.

        The behavior depends on the type of `keys`:
            * self.Record.eid_type: return the record with that element identifier.
            * dict: return the record with attributes matching `keys`.
            * list or tuple: return a list of records matching the elements of `keys`
            * None: return None.

        Args:
            keys: Fields or element identifiers to match.
            table_name (str): Name of the table to operate on.  See :any:`AbstractStorage.table`.
            match_any (bool): Only applies if `keys` is a dictionary.  If True then any key
                              in `keys` may match or if False then all keys in `keys` must match.

        Returns:
            Record: The matching data record if `keys` was a self.Record.eid_type or dict.
            list: All matching data records if `keys` was a list or tuple.
            None: No record found or ``bool(keys) == False``.

        Raises:
            ValueError: Invalid value for `keys`.
        """

    @abstractmethod
    def search(self, keys=None, table_name=None, match_any=False):
        """Find multiple records.

        The behavior depends on the type of `keys`:
            * Record.eid_type: return the record with that element identifier.
            * dict: return all records with attributes matching `keys`.
            * list or tuple: return a list of records matching the elements of `keys`
            * None: return all records.

        Args:
            keys: Fields or element identifiers to match.
            table_name (str): Name of the table to operate on.  See :any:`AbstractStorage.table`.
            match_any (bool): Only applies if `keys` is a dictionary.  If True then any key
                              in `keys` may match or if False then all keys in `keys` must match.

        Returns:
            list: Matching data records.

        Raises:
            ValueError: Invalid value for `keys`.
        """

    @abstractmethod
    def match(self, field, table_name=None, regex=None, test=None):
        """Find records where `field` matches `regex` or `test`.

        Either `regex` or `test` may be specified, not both.
        If `regex` is given, then all records with `field` matching the regular expression are returned.
        If test is given then all records with `field` set to a value that causes `test` to return True are returned.
        If neither is given, return all records where `field` is set to any value.

        Args:
            table_name (str): Name of the table to operate on.  See :any:`AbstractStorage.table`.
            field (string): Name of the data field to match.
            regex (string): Regular expression string.
            test: Callable returning a boolean value.

        Returns:
            list: Matching data records.

        Raises:
            ValueError: Invalid value for `keys`.
        """

    @abstractmethod
    def contains(self, keys, table_name=None, match_any=False):
        """Check if the specified table contains at least one matching record.

        The behavior depends on the type of `keys`:
            * self.Record.eid_type: check for the record with that element identifier.
            * dict: check for the record with attributes matching `keys`.
            * list or tuple: return the equivalent of ``map(contains, keys)``.

        Args:
            keys: Fields or element identifiers to match.
            table_name (str): Name of the table to operate on.  See :any:`AbstractStorage.table`.
            match_any (bool): Only applies if `keys` is a dictionary.  If True then any key
                              in `keys` may match or if False then all keys in `keys` must match.

        Returns:
            bool: True if the table contains at least one matching record, False otherwise.

        Raises:
            ValueError: Invalid value for `keys`.
        """

    @abstractmethod
    def insert(self, data, table_name=None):
        """Create a new record.

        If the table doesn't exist it will be created.

        Args:
            data (dict): Data to insert in table.
            table_name (str): Name of the table to operate on.  See :any:`AbstractStorage.table`.

        Returns:
            Record: The new record.
        """

    @abstractmethod
    def update(self, fields, keys, table_name=None, match_any=False):
        """Update records.

        The behavior depends on the type of `keys`:
            * self.Record.eid_type: update the record with that element identifier.
            * dict: update all records with attributes matching `keys`.
            * list or tuple: apply update to all records matching the elements of `keys`.

        Args:
            fields (dict): Data to record.
            keys: Fields or element identifiers to match.
            table_name (str): Name of the table to operate on.  See :any:`AbstractStorage.table`.
            match_any (bool): Only applies if `keys` is a dictionary.  If True then any key
                              in `keys` may match or if False then all keys in `keys` must match.

        Raises:
            ValueError: ``bool(keys) == False`` or invalid value for `keys`.
        """

    @abstractmethod
    def unset(self, fields, keys, table_name=None, match_any=False):
        """Update records by unsetting fields.

        Update only allows you to update a record by adding new fields or overwriting existing fields.
        Use this method to remove a field from the record.

        The behavior depends on the type of `keys`:
            * self.Record.eid_type: update the record with that element identifier.
            * dict: update all records with attributes matching `keys`.
            * list or tuple: apply update to all records matching the elements of `keys`.

        Args:
            fields (list): Names of fields to remove from matching records.
            keys: Fields or element identifiers to match.
            table_name (str): Name of the table to operate on.  See :any:`AbstractStorage.table`.
            match_any (bool): Only applies if `keys` is a dictionary.  If True then any key
                              in `keys` may match or if False then all keys in `keys` must match.

        Raises:
            ValueError: ``bool(keys) == False`` or invalid value for `keys`.
        """

    @abstractmethod
    def remove(self, keys, table_name=None, match_any=False):
        """Delete records.

        The behavior depends on the type of `keys`:
            * self.Record.eid_type: delete the record with that element identifier.
            * dict: delete all records with attributes matching `keys`.
            * list or tuple: delete all records matching the elements of `keys`.

        Args:
            keys: Fields or element identifiers to match.
            table_name (str): Name of the table to operate on.  See :any:`AbstractStorage.table`.
            match_any (bool): Only applies if `keys` is a dictionary.  If True then any key
                              in `keys` may match or if False then all keys in `keys` must match.

        Raises:
            ValueError: ``bool(keys) == False`` or invalid value for `keys`.
        """

    @abstractmethod
    def purge(self, table_name=None):
        """Delete all records.

        Args:
            table_name (str): Name of the table to operate on.  See :any:`AbstractStorage.table`.
        """
