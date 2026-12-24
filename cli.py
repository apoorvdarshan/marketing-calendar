"""marketing-calendar: see and add scheduled marketing posts on a page that runs on your computer.

  marketing-calendar                 open the calendar at http://localhost:6464
  marketing-calendar add '<json>'    add or update a post (add --help lists the fields)
  marketing-calendar --version

Posts are kept in ~/.marketing-calendar, or $MARKETING_CALENDAR_DATA. $MARKETING_CALENDAR_PORT changes the port.
"""
import sys

try:
    from . import add, server
except ImportError:      # run from a checkout
    import add
    import server


def main(args=None):
    args = sys.argv[1:] if args is None else args
    command = args[0] if args else "serve"
    if command in ("-h", "--help", "help"):
        print(__doc__.strip())
    elif command in ("-V", "--version"):
        from importlib.metadata import version
        print("marketing-calendar", version("marketing-calendar"))
    elif command == "serve" and len(args) < 2:
        server.main()
    elif command == "add":
        add.main(args[1:])
    else:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
