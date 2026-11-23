#include <idc.idc>

// Read-only batch IDC: write the database's disassembly settings (processor, loader/file type, compiler, memory
// model, analysis flags, type sizes, assembler and listing layout, counts) to
// <idb>.ida55-disassembly-settings.txt. Run it on a copy: ida55py/disassembly_settings.py does that.
// The last line is "settings_done=1". Powered by Claude.

static pc(h, key, off)  { fprintf(h, "%s=%d\n", key, GetCharPrm(off)); }
static ps(h, key, off)  { fprintf(h, "%s=%d\n", key, GetShortPrm(off)); }
static pl(h, key, off)  { fprintf(h, "%s=%d\n", key, GetLongPrm(off)); }
static px(h, key, off)  { fprintf(h, "%s=0x%X\n", key, GetLongPrm(off)); }

static main()
{
  auto h, i, c, name, seg, n;

  Batch(1);
  h = fopen(GetIdbPath() + ".ida55-disassembly-settings.txt", "w");
  if ( h == 0 ) { Batch(0); Exit(1); }

  name = "";
  for ( i = 0; i < 8; i = i + 1 )
  {
    c = GetCharPrm(INF_PROCNAME + i);
    if ( c == 0 ) break;
    name = name + form("%c", c);
  }
  fprintf(h, "idb_path=%s\n", GetIdbPath());
  fprintf(h, "input_file=%s\n", GetInputFile());
  fprintf(h, "input_file_path=%s\n", GetInputFilePath());
  fprintf(h, "input_md5=%s\n", GetInputMD5());
  fprintf(h, "processor=%s\n", name);
  ps(h, "db_version", INF_VERSION);
  pc(h, "lflags", INF_LFLAGS);
  ps(h, "filetype", INF_FILETYPE);
  ps(h, "ostype", INF_OSTYPE);
  ps(h, "apptype", INF_APPTYPE);
  fprintf(h, "af=0x%04X\n", GetShortPrm(INF_AF) & 0xFFFF);
  fprintf(h, "af2=0x%04X\n", GetShortPrm(INF_AF2) & 0xFFFF);
  pc(h, "compiler", INF_COMPILER);
  fprintf(h, "model=0x%02X\n", GetCharPrm(INF_MODEL) & 0xFF);
  pc(h, "sizeof_int", INF_SIZEOF_INT);
  pc(h, "sizeof_bool", INF_SIZEOF_BOOL);
  pc(h, "sizeof_enum", INF_SIZEOF_ENUM);
  pc(h, "sizeof_algn", INF_SIZEOF_ALGN);
  pc(h, "sizeof_short", INF_SIZEOF_SHORT);
  pc(h, "sizeof_long", INF_SIZEOF_LONG);
  pc(h, "sizeof_llong", INF_SIZEOF_LLONG);
  pc(h, "sizeof_ldbl", INF_SIZEOF_LDBL);
  pc(h, "asmtype", INF_ASMTYPE);
  px(h, "baseaddr", INF_BASEADDR);
  px(h, "start_cs", INF_START_CS);
  px(h, "start_ip", INF_START_IP);
  px(h, "start_ss", INF_START_SS);
  px(h, "start_sp", INF_START_SP);
  px(h, "main", INF_MAIN);
  px(h, "min_ea", INF_MIN_EA);
  px(h, "max_ea", INF_MAX_EA);
  pc(h, "demnames", INF_DEMNAMES);
  ps(h, "namelen", INF_NAMELEN);
  pc(h, "nametype", INF_NAMETYPE);
  pc(h, "xrefs", INF_XREFS);
  pc(h, "xrefnum", INF_XREFNUM);
  ps(h, "binpref", INF_BINPREF);
  pc(h, "cmtflag", INF_CMTFLAG);
  pc(h, "genflags", INF_GENFLAGS);
  pc(h, "asciiflags", INF_ASCIIFLAGS);
  px(h, "strtype", INF_STRTYPE);
  pc(h, "indent", INF_INDENT);
  pc(h, "comment_col", INF_COMMENT);
  ps(h, "margin", INF_MARGIN);

  n = 0;
  for ( seg = FirstSeg(); seg != BADADDR; seg = NextSeg(seg) ) n = n + 1;
  fprintf(h, "segments=%d\n", n);
  n = 0;
  for ( c = NextFunction(0); c != BADADDR; c = NextFunction(c) ) n = n + 1;
  fprintf(h, "functions=%d\n", n);
  fprintf(h, "structs=%d\n", GetStrucQty());
  fprintf(h, "enums=%d\n", GetEnumQty());
  fprintf(h, "settings_done=1\n");
  fclose(h);
  Batch(0);
  Exit(0);
}
