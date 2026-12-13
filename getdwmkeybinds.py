#! /usr/bin/env python3

import os, re, sys

''' getkeybinds.py - a script to print lines which apply for dwm-flexipatch

  dwm-flexipatch patches are selected by defines in patches.def.h
  dwm configures keybindings in config.def.h

  this script determines which lines will be enabled during compilation
  comments and key definitions within enabled lines are printed
  line numbers prepend group name at start/end of sections
  when #else applies, will indicate which prior groups were NOT matched
'''

''' defineistrue

  takes the value as a list, e.g., ['BAR'] of '#define FOO BAR'
  or ['FOO', '!BAR'] of '#if FOO !BAR'
  returns whether it is true
'''
def defineistrue(defines, truthparts):
  if not truthparts or truthparts == ['0'] or truthparts == ['N/A']:
    return False
  if truthparts == ['1']:
    return True
  define = truthparts[0]
  true = define[1:] not in defines if define[0] == '!' else define in defines
  for i in range(1, len(truthparts)-1, 2):
    define = truthparts[i+1]
    nxt = define[1:] not in defines if define[0] == '!' else define in defines
    if truthparts[i] == '||':
      true = true or nxt
    elif truthparts[i] == '&&':
      true = true and nxt
    else:
      print(f'ERROR parsing truth value of {" ".join(truthparts)}')
  return true

''' getkeybinds
  parses both patches.def.h and config.def.h
  prints lines from config.def.h which are included according to patches.def.h
  checks for duplicate keybindings and prints a warning

  returns a filtered list of only lines that are keybindings
    (returned list excludes comments and TAGKEYS() lines or other macros)
'''
def getkeybinds(configdef, patchesdef):
  defines = []
  with open(patchesdef, 'r') as infile:
    #defines = infile.read()
    #defines = re.findall(r'^#define[ ]+([A-Z_]+)[ ]+1$', defines, re.MULTILINE)
    # * this doesn't handle derived defines!
    for i, line in enumerate(infile.readlines()):
      line = line.strip()
      if not line.startswith('#define'):
        continue
      # not enabled or special
      if line[-1] == '0' or line.endswith('N/A'):
        continue
      parts = line.split()
      define = parts[1]
      if defineistrue(defines, parts[2:]):
        defines.append(parts[1])

  # the keybinds section is enabled/disabled based on defines
  keybind = re.compile('{ ?([^ ,]+) ?, ?([^ ,]+),')
  # a list of only the defines
  bindlist = []
  # each condition can be negated, and multiple joined with || or &&
  # there is no nesting (a new #if within a previous #if elif else)
  ifdef = re.compile(r'#(el)?if ([!A-Z_]+)( (\|\||&&) ([!A-Z_]+))?')
  with open(configdef, 'r') as infile:
    # skip to the keys section
    inkeys = False
    # the currently active define group
    define = ''
    # whether the current group applies
    defineapplies = False
    # whether we have matched some group before endif (to handle #else)
    indefinegroup = False
    # previously unused groups (to handle #else)
    previousgroups = []
    # dictionary of keys defined to the line they were defined on for conflicts
    definedkeys = {}
    stamp = lambda *msg: print(f'{i+1:4d}: {" ".join(msg)}')
    for i, line in enumerate(infile.readlines()):
      line = line.strip()
      if not inkeys:
        if line == 'static const Key keys[] = {':
          inkeys = True
          stamp(f'begin Key keys[] =')
        continue
      if line == '};':
        break
      line = re.sub('\t',' ', line)
      line = re.sub('  +',' ', line)
      # either #if or #elif, we're changing to a new group
      if ifdef.match(line):
        isif = ifdef.split(line)[1] is None
        define = line.split()[1:]
        # with a new #if clear the define group #else handling
        if isif:
          indefinegroup = False
          previousgroups = []
        # the current applicable group ends here
        if defineapplies:
          stamp(f'^^^^^ {define}')
          assert not isif, 'defineapplies was true, expected elif'
          defineapplies = False
        # we have already been matched in this group
        elif indefinegroup:
          pass
        # check whether this define applies
        elif defineistrue(defines, define):
          define = ' '.join(define)
          defineapplies = True
          indefinegroup = True
          stamp(f'vvvvv {define}')
        # add this define to list of unmatched defines
        else:
          previousgroups.append(' '.join(define))
        continue
      # the current define group is ending
      if line.startswith('#endif'):
        if defineapplies:
          defineapplies = False
          stamp(f'^^^^^ {define}')
        define = ''
        continue
      # else catches defines not met with all previous if/elif
      if line.startswith('#else'):
        # we are in the currently active group
        if defineapplies:
          stamp(f'^^^^^ {define}')
          defineapplies = False
        # we haven't matched any previous conditions
        elif not indefinegroup:
          define = f'NOT ({previousgroups[0]})'
          for group in previousgroups[1:]:
            define += f' OR ({group})'
          stamp(f'vvvvv {define}')
          defineapplies = True
        continue
      # ignore if we're within a define that doesn't apply
      if define and not defineapplies:
        continue
      # we are at either a comment or a key define
      stamp(line)
      if keybind.match(line):
        groups = keybind.split(line)
        key = f'{groups[1]}+{groups[2]}' if groups[1] != '0' else groups[2]
        if key in definedkeys:
          start = line.index(groups[1])
          count = len(line[line.index(groups[1]):line.index(groups[3])-1])
          print()
          print(line)
          print(' ' * start + '^' * count)
          print(f'WARNING line {i+1}: ' + \
                f'key \"{key}\" appears to be multiply defined')
          print('                   ' + \
                f'(previous definition in line {definedkeys[key]})')
          print()
        bindlist.append(line)
        definedkeys[key] = i+1
  return bindlist

if __name__ == '__main__':
  dwmdir = ''
  if len(sys.argv) == 2:
    if os.path.isdir(sys.argv[1]):
      dwmdir = sys.argv[1]
  configdef = os.path.join(dwmdir, 'config.def.h')
  patchesdef = os.path.join(dwmdir, 'patches.def.h')
  if not os.path.isfile(configdef) or not os.path.isfile(patchesdef):
    print('This script will print applicable dwm keybindings')
    print('  made for dwm-flexipatch to ease configuration')
    print()
    print('Either run from the dwm-flexipatch source directory,')
    print('or give the path to that directory as an argument')
    sys.exit(1)
  bindlist = getkeybinds(configdef, patchesdef)
  print()
  for bind in bindlist:
    print(bind)
