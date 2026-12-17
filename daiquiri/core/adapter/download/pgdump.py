import logging

from daiquiri.core.pgsphere import PGSPHERE_TYPES

from .base import BaseDownloadAdapter

logger = logging.getLogger(__name__)


class PgDumpAdapter(BaseDownloadAdapter):

    def set_args(self, schema_name, table_name, data_only=False):
        # command line for pg_dump:
        # pg_dump ... --dbname=postgresql://user:password@host:port/database --table=schema.table
        # pg_dump ... --user=user --host=host --port=port --dbname=database --table=schema.table

        self.args = ['pg_dump', '--no-owner']
        if data_only:
            self.args += ['--data-only', '--inserts']

        if self.database_config.get('PASSWORD'):
            if self.database_config.get('PORT'):
                dbname = '--dbname=postgresql://%(USER)s:%(PASSWORD)s@%(HOST)s:%(PORT)s/%(NAME)s'
            else:
                dbname = '--dbname=postgresql://%(USER)s:%(PASSWORD)s@%(HOST)s/%(NAME)s'

            self.args.append(dbname % self.database_config)
        else:
            if self.database_config.get('USER'):
                self.args.append('--user={USER}'.format(**self.database_config))

            if self.database_config.get('HOST'):
                self.args.append('--host={HOST}'.format(**self.database_config))

            if self.database_config.get('PORT'):
                self.args.append('--port=%(PORT)d' % self.database_config)

            self.args.append('--dbname={NAME}'.format(**self.database_config))

        self.args.append(f'--table="{schema_name}"."{table_name}"')

    def generate_binary2_rows(self, schema_name, table_name, columns, prepend=None):
        from psycopg import connect, sql

        fields = []
        for column in columns:
            field = sql.Identifier(column['name'])
            datatype = column['datatype']
            if datatype in ('char', 'char[]') or datatype in PGSPHERE_TYPES:
                field = sql.SQL('{}::text').format(field)
            fields.append(field)

        query = sql.SQL('SELECT {} FROM {}').format(
            sql.SQL(', ').join(fields), sql.Identifier(schema_name, table_name)
        )
        config = self.database_config
        with connect(
            dbname=config['NAME'],
            user=config.get('USER') or None,
            password=config.get('PASSWORD') or None,
            host=config.get('HOST') or None,
            port=config.get('PORT') or None,
        ) as connection:
            with connection.cursor(name='votable_binary2') as cursor:
                cursor.itersize = 1000
                cursor.execute(query)
                if prepend:
                    for row in cursor:
                        yield from self.prepend_row_values(row, prepend)
                else:
                    yield from cursor
