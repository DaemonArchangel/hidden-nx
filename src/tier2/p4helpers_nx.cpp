// Android ARM64 adapter for Hidden's existing CP4File/CP4Factory declarations.
// Use the engine-provided IP4 interface, when present; never invent a vtable.
// The desktop VPC build does not include this translation unit.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error This source is for the Android ARM64 support archive only.
#endif

#include "tier2/p4helpers.h"
#include "tier2/tier2.h"

CP4File::CP4File(const char *filename) : m_sFilename(filename) {}
CP4File::~CP4File() = default;

bool CP4File::Edit()
{
    return !p4 || p4->OpenFileForEdit(m_sFilename.String());
}
bool CP4File::Add()
{
    return !p4 || p4->OpenFileForAdd(m_sFilename.String());
}
bool CP4File::Revert()
{
    return !p4 || p4->RevertFile(m_sFilename.String());
}
bool CP4File::Delete()
{
    // Never report a successful destructive operation without a provider.
    return p4 && p4->OpenFileForDelete(m_sFilename.String());
}
bool CP4File::IsFileInPerforce()
{
    return p4 && p4->IsFileInPerforce(m_sFilename.String());
}
bool CP4File::SetFileType(const CUtlString &type)
{
    return p4 && p4->SetFileType(m_sFilename.String(), type.String());
}
P4FileState_t CP4File::GetFileState()
{
    return p4 ? p4->GetFileState(m_sFilename.String()) : P4FILE_UNOPENED;
}
CP4Factory::CP4Factory() : m_bDummyMode(false) {}
CP4Factory::~CP4Factory() = default;
bool CP4Factory::SetDummyMode(bool enabled)
{
    const bool previous = m_bDummyMode;
    m_bDummyMode = enabled;
    return previous;
}
void CP4Factory::SetOpenFileChangeList(const char *name)
{
    if (!m_bDummyMode && p4)
        p4->SetOpenFileChangeList(name);
}
CP4File *CP4Factory::AccessFile(const char *filename) const
{
    if (m_bDummyMode)
        return new CP4File_Dummy(filename);
    return new CP4File(filename);
}
namespace {
CP4Factory defaultFactory;
}
CP4Factory *g_p4factory = &defaultFactory;
