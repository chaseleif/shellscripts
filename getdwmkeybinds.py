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

def printkeybinds(configdef, patchesdef):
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
      # a 1 to toggle on
      if len(parts)==3 and parts[2] == '1':
        defines.append(parts[1])
        continue
      # a derived define based on other defined values
      check = parts[2]
      true = check[1:] not in defines if check[0] == '!' else check in defines
      op = 3
      val = 4
      while val < len(parts):
        check = parts[val]
        check = check[1:] not in defines if check[0] == '!' else check in defines
        if parts[op] == '||':
          true = true or check
        elif parts[op] == '&&':
          true = true and check
        else:
          print(f'{i+1:4d}: {line}')
          print('      ^^^^^^^ patchesdef.h error during parsing')
        op += 2
        val += 2
      if true:
        defines.append(parts[1])

  # the keybinds section is enabled/disabled based on defines
  keybind = re.compile('{ ?([^ ,]+) ?, ?([^ ,]+),')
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
        groups = ifdef.split(line)
        lhs = groups[2]
        lhstrue = lhs[1:] not in defines if lhs[0] == '!' else lhs in defines
        joinop = groups[4]
        # with a new #if clear the define group #else handling
        if groups[1] != 'el':
          indefinegroup = False
          previousgroups = []
        # we were in an applicable group so won't join this group
        if defineapplies:
          stamp(f'^^^^^ {define}')
          assert groups[1] == 'el', 'defineapplies was true, expected elif'
          defineapplies = False
          define = lhs if not joinop else ''.join(groups[2:4])
        # only lhs
        elif not joinop:
          define = lhs
          if lhstrue:
            defineapplies = True
        # group is composed of members joined with 'or' or 'and'
        else:
          rhs = groups[5]
          define = f'{lhs} {joinop} {rhs}'
          rhstrue = rhs[1:] not in defines if rhs[0] == '!' else rhs in defines
          if joinop == '&&' and lhstrue and rhstrue:
            defineapplies = True
          elif joinop == '||' and (lhstrue or rhstrue):
            defineapplies = True
          # there are more than 2 operands
          if groups[6]:
            groups = groups[6].split()
            op = 0
            val = 1
            while val < len(groups):
              rhs = groups[val]
              rhstrue = rhs[1:] not in defines if rhs[0] == '!' else rhs in defines
              if groups[op] == '||':
                defineapplies = defineapplies or rhstrue
              elif groups[op] == '&&':
                defineapplies = defineapplies and rhstrue
              else:
                stamp(line)
                print('      ^^^^^^^ patchesdef.h error during parsing')
              define += f' {groups[op]} {rhs}'
              op += 2
              val += 2
        indefinegroup = indefinegroup or defineapplies
        if defineapplies:
          stamp(f'vvvvv {define}')
        previousgroups.append(define)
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
        definedkeys[key] = i+1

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
  printkeybinds(configdef, patchesdef)
